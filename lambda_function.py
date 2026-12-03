import json
import os
import math
import time
from datetime import datetime, timezone

import boto3

S3_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME", "cycu-anomaly-logs-2026").strip()
SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "").strip()

s3_client = boto3.client("s3")
sns_client = boto3.client("sns")


def compute_anomaly_score(value, history_window):
    """
    輕量化異常評分：以歷史視窗的平均與標準差計算 Z 分數，
    再轉換為 0~1 的評分（越接近 1 越異常）。
    注意：此處為統計方法，並非 Isolation Forest。
    """
    n = len(history_window)
    mean_val = sum(history_window) / n
    variance = sum((x - mean_val) ** 2 for x in history_window) / n
    std_val = math.sqrt(variance) if variance > 0 else 1.0

    z_dist = abs(value - mean_val) / std_val
    anomaly_score = 1.0 - math.exp(-0.5 * (z_dist ** 2))
    return round(anomaly_score, 4), round(mean_val, 2)


def lambda_handler(event, context):
    start_time = time.time()

    # 直接測試事件輸入
    device_id = event.get("device_id", "SENSOR-NODE-01")
    current_value = float(event.get("sensor_value", 68.5))
    history_window = event.get(
        "history_window", [49.8, 50.2, 51.0, 49.5, 50.1, 48.9, 50.4, 51.2]
    )

    # 1. 異常評分
    score, baseline = compute_anomaly_score(current_value, history_window)
    is_anomaly = score >= 0.85
    status = "CRITICAL_ANOMALY" if is_anomaly else "NORMAL"

    timestamp_iso = datetime.now(timezone.utc).isoformat()
    latency_ms = round((time.time() - start_time) * 1000, 2)

    log_payload = {
        "timestamp": timestamp_iso,
        "device_id": device_id,
        "sensor_value": current_value,
        "baseline_mean": baseline,
        "anomaly_score": score,
        "status": status,
        "inference_latency_ms": latency_ms,
    }

    # 2. 寫入 S3
    file_key = f"telemetry-logs/{device_id}/{timestamp_iso}.json"
    s3_client.put_object(
        Bucket=S3_BUCKET_NAME,
        Key=file_key,
        Body=json.dumps(log_payload, ensure_ascii=False, indent=2),
        ContentType="application/json",
    )

    # 3. 異常時發送 SNS 通知
    alert_sent = False
    if is_anomaly and SNS_TOPIC_ARN:
        alert_message = (
            f"【雲端監控系統 - 異常告警通知】\n"
            f"設備編號：{device_id}\n"
            f"偵測時間：{timestamp_iso}\n"
            f"當前數值：{current_value}（基準平均：{baseline}）\n"
            f"異常評分：{score}（閾值：0.85）\n"
            f"S3 歸檔路徑：s3://{S3_BUCKET_NAME}/{file_key}\n"
            f"系統狀態：已寫入 S3 並發送通知。"
        )
        sns_client.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=f"[ALERT] 設備 {device_id} 偵測到數值異常 ({current_value})",
            Message=alert_message,
        )
        alert_sent = True

    total_latency_ms = round((time.time() - start_time) * 1000, 2)

    return {
        "statusCode": 200,
        "body": json.dumps(
            {
                "message": "Telemetry processed successfully",
                "data": log_payload,
                "s3_archived": f"s3://{S3_BUCKET_NAME}/{file_key}",
                "sns_alert_triggered": alert_sent,
                "end_to_end_latency_ms": total_latency_ms,
            },
            ensure_ascii=False,
        ),
    }