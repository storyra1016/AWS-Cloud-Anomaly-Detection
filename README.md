# AWS Serverless 異常偵測與警示（模擬資料）

本專案以模擬感測節點（`CYCU-LAB-SENSOR-01`）為情境，分為兩個獨立部分：
1. **本機離線實驗（`benchmark_experiment.py`）**：以 Python 產生 1,000 筆模擬時序資料（注入 3% 異常），比較 Static Threshold、Z-Score 與 Isolation Forest（加入局部變化率特徵）三種偵測方法。
2. **AWS 雲端流程測試（`lambda_function.py`）**：以手動輸入的測試事件觸發 AWS Lambda（Python 3.12），計算統計基準異常評分（閾值 `0.85`），將每筆結果存入 Amazon S3（共 11 筆紀錄），異常時透過 Amazon SNS 寄出電子郵件警示（單次異常端到端測試時間 `449.72 ms`）。

![實驗波形與三模型對比圖表](anomaly_detection_result.png)

## 檔案說明
- `lambda_function.py`：Lambda 函式（統計評分、寫入 S3、發送 SNS）
- `benchmark_experiment.py`：本機離線實驗（三種偵測方法比較）
- `test_event.json` / `test_event_normal.json`：異常（`68.5`）與正常（`50.3`）測試事件
- `anomaly_detection_result.png`：離線實驗結果圖

## 實驗限制
- 資料皆為模擬，Lambda 以測試事件手動觸發，尚未連接實體感測器。
- Isolation Forest 僅在本機離線執行，未部署至 AWS Lambda（`F1-Score = 1.0000` 為人工設計模擬資料之離線結果，不代表真實設備表現）。
- 權限排除紀錄：因 AWS Academy 沙盒環境限制修改 Lambda 角色權限，改於 SNS 主題端設定 Resource-based Policy，僅允許該角色（`arn:aws:iam::<ACCOUNT_ID>:role/lambda-run-role`）發布通知。
- AWS 實驗環境已於 2026/11/30 後關閉，無法重跑。
