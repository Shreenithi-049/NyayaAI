# OpenNyAI English checkpoints

The installed pair uses six MiniLM layers, hidden size 384 and matching 30,522-token vocabularies. BertForTokenClassification produces 29 BIO classes including O for 14 entity types. BertForSequenceClassification scores 13 rhetorical roles. Both passed finite-weight, label, tokenizer and CPU forward checks. See [validation](results/colab-validation.json) and [test metrics](EVALUATION_REPORT.md).

Both jobs ran five epochs at learning rate 0.00003. NER used batch 8 with positive token weight 2. Roles used batch 16. Development macro F1 selected epoch 4 for both (0.7622 and 0.4597 respectively). The user reports a free Colab T4. Local verification establishes checkpoint behavior and test scores, without independently observing GPU hardware or precision.

Fine-tuning used sentence-transformers/all-MiniLM-L6-v2, local snapshot 1110a243fdf4706b3f48f1d95db1a4f5529b4d41. CPU PyTorch 2.14.1 and Transformers 4.57.6 were already available. The trainer initializes separate token and sequence classification heads and updates encoder and head using AdamW, seed 42, gradient clipping 1, length 256, stride 48 and selection by development macro F1. NER uses BIO tags aligned to tokenizer offsets. Test scoring and CPU serving aggregate overlapping token logits before span reconstruction. Roles average logits over windows.

Use for English reading assistance. Inspect source passages for role confusion, especially opposing submissions, precedent treatment and reasons. The heads do not perform OCR, translation, evidence adjudication or question answering.

## Historical JURIX experiments

The role pilot used batch 8, learning rate 0.00003, two epochs. The NER pilot used batch 4, learning rate 0.00008 and up to eight epochs. Unweighted NER stalled at zero development F1. A second trial weighted entity tokens by 8 with patience 5 and selected epoch 5. The reported test set was reused across experiments. Treat these results as exploratory. Only PROVISION is trained for NER. Party roles, amounts, exhibits, dates, named Acts, and evidence events use rules. No multilingual model was trained.

The local weighted directory contains both heads, model.safetensors, tokenizer files, id2label and label2id in config.json, and metrics.json. By default neither pilot runs in the application. Set NYAYAAI_MODULE2_MODELS only for research with the documented limitations. No deployment approval is implied. See TESTING_GUIDE.md for CPU and GPU commands.
