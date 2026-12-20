# CLINC advisory integration

The original historical training script is retained in research/voqua_eval.py. It used word and character TF-IDF features with LinearSVC. The saved local artifact is data/research_eval/clinc_intent.joblib, containing the fitted pipeline. Earlier candidate run reported 15,095 training examples and 151 classes, scikit-learn 1.10.0. The human-transcribed prior evaluation was on CLINC, not on the booking task.

Historical exploratory threshold rule: if the largest decision score is below -0.5057465789824185 or the difference between the largest and second-largest score is below 0.06299921339663583, predict oos. Otherwise take the highest-scoring label. These decision scores are not probabilities. The adapter uses the same thresholds, but relevant labels only suggest clarification; all other predictions defer to a generic message. There is no conversion from arbitrary labels to booking actions.

| Metric | Before | After historical tuning |
|---|---:|---:|
| Accuracy | 79.58% | 86.38% |
| Macro F1 | 85.28% | 89.28% |
| OOS recall | 21.10% | 64.30% |

The saved binary and raw 20 GB corpus are on the original machine, not in this package. The evaluation metrics are historical rather than independently reproduced in this build. AppTek audio was used for research matching/evaluation, not for this CLINC classifier's training. No ASR integration is claimed. Domain-specific accuracy and latency against real incoming caller transcripts are not measured.

Tests exercise the adapter's thresholds, nonfinite scores, unknown outputs, inference failure, context, absent file, and the actual webhook's advisory-only behavior. A separately trained small synthetic fixture can verify the serialized sklearn pipeline interface, but is not CLINC benchmark evidence. The operator must run research.check_clinc with their own original trusted artifact for a live model confirmation.

Never load arbitrary third-party joblib files, which can execute code. Keep the model and data outside the public repository (data/ is ignored).
