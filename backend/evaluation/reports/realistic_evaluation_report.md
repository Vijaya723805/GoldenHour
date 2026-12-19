# GoldenHour Realistic Evaluation Report

- **Generated At:** 2026-12-19T05:36:39.447912Z
- **Dataset:** challenging_dataset (80 diverse UPI screenshots across PhonePe, Google Pay, Paytm, BHIM)
- **Total Test Samples:** 80
- **Evaluation Duration:** 270.2s

## 1. OCR Extraction Accuracy (Raw OCR vs Expected Tokens)
- **Token Recognition Accuracy:** 77.33% (723/935)
- **Average Character Similarity:** 92.94%

## 2. Independent Field Extraction Accuracy (7 Fields)
- **Overall Field Accuracy:** 64.11% (359/560 correct | 75 missing | 126 incorrect)

| Field | Total | Correct | Missing | Incorrect | Accuracy % | Avg Conf | Manual Review Flagged |
|---|---:|---:|---:|---:|---:|---:|---:|
| `transaction_amount` | 80 | 48 | 15 | 17 | 60.0% | 0.657 | 29 |
| `transaction_date` | 80 | 67 | 12 | 1 | 83.75% | 0.696 | 27 |
| `transaction_time` | 80 | 71 | 9 | 0 | 88.75% | 0.652 | 29 |
| `upi_id` | 80 | 55 | 11 | 14 | 68.75% | 0.631 | 37 |
| `transaction_id` | 80 | 67 | 8 | 5 | 83.75% | 0.708 | 34 |
| `payer_details` | 80 | 32 | 13 | 35 | 40.0% | 0.588 | 49 |
| `payee_details` | 80 | 19 | 7 | 54 | 23.75% | 0.705 | 33 |

## 3. Confidence Calibration & Manual Verification
- **High-Confidence (>= 0.75) Accuracy:** 82.3% (265/322)
- **Low-Confidence (< 0.75) Accuracy:** 39.5% (94/238)
- **Mean Confidence (Correct vs Incorrect):** 0.779 vs 0.455
- **Errors Flagged for Manual Verification:** 144/201 (71.64%)

## 4. Transaction Classification Accuracy
- **Payment App Classification:** 93.75% (75/80)
- **Transaction Status Classification:** 90.0% (72/80)
- **Scam / Transaction Category Classification:** 77.5% (62/80)
- **Combined Classification Accuracy:** 87.08%

## 5. Fraud Detection Metrics (Binary Fraud vs Legitimate)
- **Precision:** 89.74%
- **Recall:** 72.92%
- **F1-Score:** 80.46%
- **Accuracy:** 78.75% (63/80 correct | TP=35, FP=4, TN=28, FN=13)

## 6. Quality Profile Breakdown
| Quality Profile | Samples | OCR Token Acc | OCR Char Sim | Field Extraction Acc |
|---|---:|---:|---:|---:|
| `clean_hd` | 8 | 89.01% | 97.01% | 85.71% |
| `clean_standard` | 16 | 88.3% | 96.45% | 88.39% |
| `whatsapp_compressed` | 16 | 86.32% | 96.37% | 66.07% |
| `low_res_compressed` | 8 | 47.92% | 82.35% | 33.93% |
| `motion_blur` | 8 | 77.17% | 91.96% | 64.29% |
| `low_contrast_dark` | 8 | 61.05% | 86.8% | 33.93% |
| `slight_skew_noisy` | 8 | 80.22% | 94.31% | 60.71% |
| `whatsapp_double_jpeg` | 8 | 69.57% | 91.29% | 53.57% |
