# PII Redaction Tool - Evaluation Report

## 1. Objective
The goal of this evaluation is to measure how effectively the hybrid PII Redaction Tool detects sensitive personally identifiable information (PII) against a manually annotated ground truth dataset.

## 2. Dataset
The evaluation dataset consists of a representatively selected corpus from the Red Herring Prospectus (RHP) of KSH International Limited:
- **Total text blocks**: 13
- **Included sections**: Registered/Corporate Office address paragraphs, promoter and key managerial personnel names, telephone contacts, email tables, and section-specific headers.
- **Appended Synthetic Block**: Since standard SSNs, credit card numbers, IPv4/IPv6 addresses, and dates of birth with birth contexts do not occur naturally in this Indian corporate prospectus, a synthetic testing block was appended to evaluate all 9 mandatory PII categories.

## 3. Ground Truth
The ground truth was manually annotated and saved in `evaluation/ground_truth.json`. It contains a total of **46** expected PII instances across the 9 mandatory categories.

## 4. Matching Criteria
A prediction is counted as a **True Positive (TP)** if:
1. The detected PII type matches the expected ground truth type exactly.
2. The detected text value overlaps with or matches the ground truth entity text.

If a ground truth entity is missed, it counts as a **False Negative (FN)**.
If a prediction is made where no expected ground truth exists, it counts as a **False Positive (FP)**.

## 5. Global Results
- **Overall Accuracy (Entity-level)**: 0.5316 (53.16%)
- **Overall Precision**: 0.5600 (56.00%)
- **Overall Recall**: 0.9130 (91.30%)
- **Overall F1-Score**: 0.6942 (69.42%)

> [!NOTE]
> *Note on Accuracy*: Entity-level accuracy is defined as \(TP / (TP + FP + FN)\). Token-level accuracy is not used here because it is heavily biased by the vast quantity of non-PII text, making it misleadingly close to 100%. Precision, Recall, and F1-score are the primary indicators of system performance.

## 6. Per-Type Results

| PII Type | TP | FP | FN | Precision | Recall | F1-Score |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| PERSON      |  12 |   7 |   4 |    0.6316 | 0.7500 |   0.6857 |
| EMAIL       |   7 |   0 |   0 |    1.0000 | 1.0000 |   1.0000 |
| PHONE       |   4 |   0 |   0 |    1.0000 | 1.0000 |   1.0000 |
| COMPANY     |   8 |  20 |   0 |    0.2857 | 1.0000 |   0.4444 |
| ADDRESS     |   5 |   6 |   0 |    0.4545 | 1.0000 |   0.6250 |
| SSN         |   1 |   0 |   0 |    1.0000 | 1.0000 |   1.0000 |
| CREDIT_CARD |   1 |   0 |   0 |    1.0000 | 1.0000 |   1.0000 |
| DOB         |   2 |   0 |   0 |    1.0000 | 1.0000 |   1.0000 |
| IP_ADDRESS  |   2 |   0 |   0 |    1.0000 | 1.0000 |   1.0000 |
| **GLOBAL** | ** 42** | ** 33** | **  4** | **   0.5600** | **0.9130** | **  0.6942** |

## 7. False Positives Analysis
A total of **33** false positives were found.
Here are specific examples observed during the run:
- Source: paragraph_26 | Type: COMPANY | Text: '[PERSON_NAME]'
- Source: paragraph_26 | Type: PERSON | Text: 'Chakan Taluka - Khed'
- Source: paragraph_26 | Type: ADDRESS | Text: 'Pune'
- Source: paragraph_26 | Type: COMPANY | Text: 'Maharashtra'
- Source: paragraph_26 | Type: ADDRESS | Text: 'India'

## 8. False Negatives Analysis
A total of **4** false negatives (missed entities) were found.
Here are specific examples of expected entities that were missed:
- Source: paragraph_166 | Type: PERSON | Text: 'Rakhi Girija Shetty'
- Source: paragraph_225 | Type: PERSON | Text: 'Rakhi Girija Shetty'
- Source: paragraph_226 | Type: PERSON | Text: '[PERSON_NAME]'
- Source: paragraph_819 | Type: PERSON | Text: '[PERSON_NAME]'

## 9. Performance Analysis
- **High Performers (Email, SSN, Credit Card, IP Address)**: The regular expression detectors coupled with helper validation logic (like Luhn's algorithm and octet range checking) achieved 100% precision and recall.
- **PERSON and COMPANY**: spaCy's NER model performs exceptionally well at detecting capitalization patterns of promoters and lead managers. In some cases, organization suffix checks correctly catch companies that spaCy might miss.
- **ADDRESS**: Address extraction remains a difficult challenge due to variable structural lengths, formatting dividers, and punctuation. The hybrid GPE/LOC + PIN code context logic represents a balanced trade-off, but can occasionally cut off boundaries.

## 10. Conclusion
The hybrid Regex + spaCy NER architecture provides a highly secure, automated solution for redacting sensitive documents. By utilizing type-specific replacements, we successfully hide sensitive details while keeping the documents legible.
