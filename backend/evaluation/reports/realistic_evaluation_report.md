# GoldenHour Realistic Evaluation Report

- **Generated At:** 2026-12-19T04:37:09.378857Z
- **Dataset:** challenging_dataset (80 diverse UPI screenshots across PhonePe, Google Pay, Paytm, BHIM)
- **Total Test Samples:** 80
- **Evaluation Duration:** 17.73s

## 1. OCR Extraction Accuracy (Raw OCR vs Expected Tokens)
- **Token Recognition Accuracy:** 61.5% (575/935)
- **Average Character Similarity:** 82.14%

## 2. Independent Field Extraction Accuracy (7 Fields)
- **Overall Field Accuracy:** 57.86% (324/560 correct | 147 missing | 89 incorrect)

| Field | Total | Correct | Missing | Incorrect | Accuracy % | Avg Conf | Manual Review Flagged |
|---|---:|---:|---:|---:|---:|---:|---:|
| `transaction_amount` | 80 | 67 | 6 | 7 | 83.75% | 0.633 | 53 |
| `transaction_date` | 80 | 53 | 26 | 1 | 66.25% | 0.562 | 37 |
| `transaction_time` | 80 | 49 | 26 | 5 | 61.25% | 0.495 | 43 |
| `upi_id` | 80 | 31 | 21 | 28 | 38.75% | 0.585 | 31 |
| `transaction_id` | 80 | 52 | 25 | 3 | 65.0% | 0.479 | 67 |
| `payer_details` | 80 | 29 | 25 | 26 | 36.25% | 0.48 | 54 |
| `payee_details` | 80 | 43 | 18 | 19 | 53.75% | 0.637 | 26 |

## 3. Confidence Calibration & Manual Verification
- **High-Confidence (>= 0.75) Accuracy:** 83.94% (209/249)
- **Low-Confidence (< 0.75) Accuracy:** 36.98% (115/311)
- **Mean Confidence (Correct vs Incorrect):** 0.755 vs 0.276
- **Errors Flagged for Manual Verification:** 196/236 (83.05%)

## 4. Transaction Classification Accuracy
- **Payment App Classification:** 97.5% (78/80)
- **Transaction Status Classification:** 86.25% (69/80)
- **Scam / Transaction Category Classification:** 83.75% (67/80)
- **Combined Classification Accuracy:** 89.17%

## 5. Fraud Detection Metrics (Binary Fraud vs Legitimate)
- **Precision:** 94.74%
- **Recall:** 75.0%
- **F1-Score:** 83.72%
- **Accuracy:** 82.5% (66/80 correct | TP=36, FP=2, TN=30, FN=12)

## 6. Quality Profile Breakdown
| Quality Profile | Samples | OCR Token Acc | OCR Char Sim | Field Extraction Acc |
|---|---:|---:|---:|---:|
| `clean_hd` | 8 | 81.32% | 93.46% | 80.36% |
| `clean_standard` | 16 | 82.45% | 93.88% | 83.93% |
| `whatsapp_compressed` | 16 | 78.95% | 93.58% | 73.21% |
| `low_res_compressed` | 8 | 19.79% | 54.99% | 12.5% |
| `motion_blur` | 8 | 17.39% | 47.96% | 14.29% |
| `low_contrast_dark` | 8 | 53.68% | 79.19% | 53.57% |
| `slight_skew_noisy` | 8 | 67.03% | 87.33% | 60.71% |
| `whatsapp_double_jpeg` | 8 | 53.26% | 83.51% | 42.86% |
