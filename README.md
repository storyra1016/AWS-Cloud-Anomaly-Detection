# AWS Serverless 異常偵測與警示（模擬資料）

本專案以模擬感測節點（`CYCU-LAB-SENSOR-01`）為情境，分為兩個獨立部分，兩者之間沒有資料串接：

1. **本機離線實驗**（`benchmark_experiment.py`）：以 Python 產生 1,000 筆模擬時序資料（人工注入 3% 異常），比較三種偵測方法。
2. **AWS 雲端流程測試**（`lambda_function.py`）：以手動輸入的測試事件觸發 AWS Lambda（Python 3.12），計算統計基準異常評分（閾值 `0.85`），將每筆結果存入 Amazon S3，異常時透過 Amazon SNS 寄出電子郵件警示。

> 資料皆為模擬，Lambda 以測試事件手動觸發，尚未連接實體感測器。

## 一、離線實驗結果

![離線實驗結果圖](anomaly_detection_result.png)

| 偵測方法 | Precision | Recall | F1 |
|---|---|---|---|
| Static Threshold（50 ± 6.5） | 1.0000 | 0.5000 | 0.6667 |
| Z-Score（\|Z\| > 3） | 1.0000 | 0.5000 | 0.6667 |
| Isolation Forest（數值＋局部變化率） | 1.0000 | 1.0000 | 1.0000 |

- 異常類型 A（15 筆）：數值突波，超出門檻。
- 異常類型 B（15 筆）：數值仍在門檻內，但與前後點落差異常。
- 局部變化率：每點與前、後一點差值的較小者。
- 資料與異常皆為人工設計，類型 B 刻意落在門檻內；`contamination` 參數設為真實注入比例（3%），實際應用中此比例未知。結果僅說明方法差異，不代表真實設備上的表現。
- Isolation Forest 只在本機執行，未部署到 Lambda。

## 二、雲端流程測試（2026 年 11 月執行）

流程：測試事件 → Lambda → S3（存檔）＋ SNS（警示信）

| 測試事件 | 感測值 | 異常評分 | 判定 | 發送 SNS |
|---|---|---|---|---|
| `test_event_normal.json` | 50.3 | 0.0261 | NORMAL | 否 |
| `test_event.json` | 68.5 | 1.0 | CRITICAL_ANOMALY | 是 |

- Lambda 以歷史視窗（8 個點）的平均與標準差計算 Z 分數，再轉成 0～1 的評分，為統計方法，非機器學習。
- S3 共 11 筆紀錄：1 筆異常、10 筆正常。
- 單次端到端時間：正常 252.67 ms、異常 449.72 ms（含 S3 寫入，異常多一次 SNS 發送）。單次測試，不代表穩定效能。

### Lambda 設定
環境變數：`S3_BUCKET_NAME`、`SNS_TOPIC_ARN`（程式不含真實值，部署時自行設定）。

## 三、執行方式（離線實驗）

```bash
python -m venv .venv
# Windows：.venv\Scripts\activate    macOS/Linux：source .venv/bin/activate
pip install numpy matplotlib scikit-learn
python benchmark_experiment.py
```

執行後會印出三種方法的 Precision／Recall／F1，並產生 `anomaly_detection_result.png`。已固定隨機種子（42）。

## 四、檔案說明

- `lambda_function.py`：Lambda 函式（統計評分、寫入 S3、發送 SNS）
- `benchmark_experiment.py`：本機離線實驗
- `test_event.json`／`test_event_normal.json`：異常（68.5）與正常（50.3）測試事件
- `anomaly_detection_result.png`：離線實驗結果圖

## 五、排錯紀錄

- 環境變數值前多一個空格，造成 S3 `Invalid bucket name`：重新輸入，並在程式中加 `.strip()`。
- SNS `AuthorizationError`：AWS Academy 環境不允許修改 Lambda 角色權限，改在 SNS 主題設定存取政策，僅允許該角色（`arn:aws:iam::<ACCOUNT_ID>:role/...`）發布。
- 程式順序為先寫 S3、再發 SNS，SNS 失敗時 S3 已寫入，造成紀錄與警示不一致；刪除無效紀錄後重新測試。

## 六、限制

- 資料皆為模擬，尚未連接實體感測器。
- Isolation Forest 僅在本機離線執行，未部署到 Lambda。
- AWS 實驗環境已關閉，無法重跑；截圖與紀錄見書審資料。
