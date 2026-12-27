---
name: use-foundation-vision-models
description: Apply DINO, SigLIP, CLIP, SAM and open-vocabulary detectors for zero-shot labels, search, features and pseudo-labelling, with prompt, score and licence care. Use when there are few labels, zero-shot scores all look tiny, text prompts find nothing, or legal asks whether SAM 3 or DINOv3 can ship.
license: MIT
metadata:
  subcategory: recognition
  technologies: sam, dinov3, siglip, grounding-dino, transformers
  stage: design
  level: mid
  environment: gpu
  tools: python
  outputs: model choice with licence record, baseline result, pseudo-label workflow
  related: train-image-classifiers, build-labeling-pipelines, distill-models, train-instance-segmentation, choose-embedding-models
  version: '1.0'
  provenance: original
---

# Use foundation vision models

End state: a labelled test set of a few hundred images shows what the pretrained model achieves on your data, and the choice to use, tune or distil it follows from that number.

## Decisions

| Task | Start with | Then |
|---|---|---|
| Similarity search, clustering, few-shot classes | DINO features with kNN or a linear probe | Fine-tune the last blocks |
| Free-text labels or image search | SigLIP 2 or CLIP | Linear probe on the same features |
| Boxes from a text phrase | Grounding DINO, OWLv2, SAM 3 | Use as teacher for a small detector |
| Masks from clicks or boxes | SAM 2 | Correct and train a small segmenter |
| Every instance of a named concept, with masks | SAM 3 | Same |

Licences at the end of 2026:

- **SAM 2, Grounding DINO**: Apache-2.0.
- **SAM 3 and DINOv3**: Meta's own licences. They allow broad use but prohibit military, weapons, nuclear and espionage purposes, must be passed on with derivatives, and SAM 3 checkpoints need an access request.
- **DINOv2**: Apache-2.0, a common fallback when custom terms are not acceptable.

## Workflow

1. **Build the test set before looking at outputs.** Impressive demos hide systematic failures on industrial, medical, thermal and overhead views.
2. **Run the simplest baseline**: cached features and nearest neighbours.
3. **Use the model's own processor**, including input size and text padding.

   ```python
   import torch
   from transformers import AutoModel, AutoProcessor

   name = "google/siglip2-base-patch16-224"
   model, processor = AutoModel.from_pretrained(name).eval(), AutoProcessor.from_pretrained(name)

   def label_scores(image, labels):
       texts = [f"This is a photo of {label}." for label in labels]
       batch = processor(text=texts, images=image, padding="max_length", return_tensors="pt")
       with torch.inference_mode():
           return torch.sigmoid(model(**batch).logits_per_image)[0]
   ```

4. **Pick thresholds per concept** on labelled data.
5. **Distil for production.** Label automatically, review the uncertain band by hand, then train a small model that you control.

## Pitfalls

- **SigLIP scores are independent sigmoids.** They do not sum to 1, and a correct match may score low in absolute terms. CLIP uses softmax over the given labels, so it always names a winner, even if none fits. Add "something else" prompts and thresholds.
- **SigLIP needs `padding="max_length"`.** With normal padding it still runs, with clearly worse scores.
- **Grounding DINO expects lower-case phrases ending in a period**, separated by periods: `a cat. a remote control.`
- **Prompts are hyperparameters.** "defect" finds nothing; "scratch on metal surface" may work. Test ten wordings, and report the choice on data that was not used for it.
- **SAM's predicted IoU is not correctness.** It rates the outline, not whether this was the wanted object. A click is ambiguous between part and whole, so read all candidate masks.
- **Image sides must be multiples of the patch size**, 14 for DINOv2 and 16 for DINOv3. Hard-coded token-grid code breaks when moving between them.
- **Negation, counting and left/right are weak** in contrastive text models. "No helmet" retrieves helmets.
- **Pseudo-labels copy the teacher's blind spots.** Always keep a human-labelled test set outside the loop.

## Verify

- Report the metric per class and per capture condition against a small supervised baseline.
- Plot score histograms for matching and non-matching images; without a gap no threshold will help.
- Measure the correction rate in pseudo-labels on a random sample, not on the low-confidence ones only.
- Archive licence text, model revision and access terms with the release.

## References

- [SigLIP in Transformers](https://huggingface.co/docs/transformers/model_doc/siglip)
- [SAM 3 repository and licence](https://github.com/facebookresearch/sam3)
- [DINOv3 licence](https://github.com/facebookresearch/dinov3/blob/main/LICENSE.md)
- [Grounding DINO](https://github.com/IDEA-Research/GroundingDINO)
