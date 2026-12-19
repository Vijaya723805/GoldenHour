# GoldenHour Realistic Evaluation Report

- **Generated At:** 2026-12-19T15:37:38.313756Z
- **Dataset:** challenging_dataset (80 diverse UPI screenshots across PhonePe, Google Pay, Paytm, BHIM)
- **Total Test Samples:** 80 (Completed: 80, Failed: 0)
- **Evaluation Duration:** 466.68s

## 1. OCR Extraction Accuracy (Raw OCR vs Expected Tokens)
- **Token Recognition Accuracy:** 77.75% (727/935)
- **Average Character Similarity:** 92.8%

## 2. Independent Field Extraction Accuracy (7 Fields & Core 5 Fields)
- **Core 5-Field Accuracy (UTR, Amount, Date, Time, Payee UPI ID):** 85.0% (340/400)
- **Overall 7-Field Accuracy:** 70.0% (392/560 correct | 48 missing | 120 incorrect)

| Field | Total | Correct | Missing | Incorrect | Accuracy % | Avg Conf | Manual Review Flagged |
|---|---:|---:|---:|---:|---:|---:|---:|
| `transaction_amount` | 80 | 71 | 2 | 7 | 88.75% | 0.792 | 16 |
| `transaction_date` | 80 | 68 | 10 | 2 | 85.0% | 0.715 | 25 |
| `transaction_time` | 80 | 72 | 8 | 0 | 90.0% | 0.657 | 31 |
| `upi_id` | 80 | 63 | 9 | 8 | 78.75% | 0.665 | 29 |
| `transaction_id` | 80 | 66 | 5 | 9 | 82.5% | 0.761 | 24 |
| `payer_details` | 80 | 29 | 9 | 42 | 36.25% | 0.614 | 51 |
| `payee_details` | 80 | 23 | 5 | 52 | 28.75% | 0.725 | 31 |

## 3. Confidence Calibration & Manual Verification
- **High-Confidence (>= 0.75) Accuracy:** 88.67% (313/353)
- **Low-Confidence (< 0.75) Accuracy:** 38.16% (79/207)
- **Mean Confidence (Correct vs Incorrect):** 0.792 vs 0.498
- **Errors Flagged for Manual Verification:** 128/168 (76.19%)

## 4. Transaction Classification Accuracy
- **Payment App Classification:** 91.25% (73/80)
- **Transaction Status Classification:** 92.5% (74/80)
- **Scam / Transaction Category Classification:** 82.5% (66/80)
- **Combined Classification Accuracy:** 88.75%

## 5. Fraud Detection Metrics (Binary Fraud vs Legitimate)
- **Precision:** 90.0%
- **Recall:** 75.0%
- **F1-Score:** 81.82%
- **Accuracy:** 80.0% (64/80 correct | TP=36, FP=4, TN=28, FN=12)

## 6. Quality Profile Breakdown
| Quality Profile | Samples | OCR Token Acc | OCR Char Sim | Field Extraction Acc |
|---|---:|---:|---:|---:|
| `clean_hd` | 8 | 89.01% | 96.88% | 78.57% |
| `clean_standard` | 16 | 87.77% | 96.41% | 89.29% |
| `whatsapp_compressed` | 16 | 87.37% | 96.09% | 78.57% |
| `low_res_compressed` | 8 | 51.04% | 83.84% | 44.64% |
| `motion_blur` | 8 | 77.17% | 89.75% | 64.29% |
| `low_contrast_dark` | 8 | 58.95% | 87.17% | 42.86% |
| `slight_skew_noisy` | 8 | 80.22% | 94.29% | 66.07% |
| `whatsapp_double_jpeg` | 8 | 71.74% | 91.09% | 67.86% |
