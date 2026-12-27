---
name: build-federated-learning
description: Train models across devices or institutions that keep their data local, handling skewed data, dropouts, secure aggregation and real privacy limits. Use when hospitals, banks or phones cannot pool raw data, the global model oscillates or underperforms local models, clients drop mid-round, or stakeholders believe federation alone guarantees privacy. Not for noise calibration theory; see apply-differential-privacy.
license: MIT
metadata:
  subcategory: private-computation
  technologies: flower, pytorch, python
  stage: design
  level: staff
  environment: distributed ml across organisations or devices
  tools: flower
  outputs: federation design, training app, threat statement, baseline comparison
  related: apply-differential-privacy, use-trusted-execution-environments, use-homomorphic-encryption, track-ml-experiments, conduct-privacy-impact-assessment
  version: '1.0'
  provenance: original
---

# Build federated learning

End state: a model that beats every participant's local model on their own held-out data, with a written statement of who can learn what from the updates.

## Workflow

1. **Prove the need with three baselines** on a simulation of the split: each site alone, the federated model, and the pooled upper bound if any shareable data exists. If federated training does not beat local training, stop.
2. **Classify the setting.** Cross-silo means 2 to 100 reliable organisations with much data each, all taking part in every round. Cross-device means thousands or more phones, of which few are available and most are seen once. Algorithms that keep state per client work only in the first.
3. **Align the data before the model.** Units, label definitions, scanner types and missing-value codes differ between sites. Run an identical schema and distribution report at every site. This is usually the longest phase.
4. **Start with FedAvg**, one to five local epochs, and weights proportional to example count. In Flower's Message API the server app runs a strategy such as `FedAvg(fraction_train=..., min_train_nodes=..., min_available_nodes=...)`. Imports from `flwr.client`, `flwr.server` and `flwr.common` are deprecated in favour of `flwr.clientapp`, `flwr.serverapp` and `flwr.app`.
5. **Tune the two learning rates separately**: client and server.
6. **Add protections in layers**, from the table below.
7. **Version everything per round**: model hash, participants, configuration and metrics by site.

## What each protection covers

| Measure | Stops | Does not stop |
|---|---|---|
| Local data only | Raw records leaving | Reconstruction from gradients, membership inference |
| Secure aggregation | Server viewing one site's update | Leakage from the sum; useless with two parties, since each can subtract itself |
| Central differential privacy | Inference from the final model | A malicious server, unless combined with the row above |
| Robust aggregation | Some poisoned updates | Works against secure aggregation, which hides outliers |

## When sites differ strongly

- Loss oscillates between rounds: fewer local steps, a lower client rate, or FedProx.
- Batch normalisation mixes incompatible statistics. Use group normalisation or keep the normalisation layers local.
- One site loses out: personalise by fine-tuning the last layers locally, and report the worst site, not merely the mean.

## Pitfalls

- Small batches and single local steps make gradient inversion easy. Images have been rebuilt from such updates.
- Weighting by example count lets one large site dominate, and discloses its size.
- Global evaluation on the coordinator's own dataset hides failures at sites with different populations. Evaluate locally and send back metrics, remembering that metrics on ten patients are themselves a leak.
- Stragglers bias the model towards sites with quick hardware. Track participation per site.
- Preprocessing constants such as a global mean need a federated computation as well. Taking them from one site shifts the others.

## Verify

- With an identical random split, federated training matches centralised training closely. A gap here is a bug, not heterogeneity.
- Stop a client in the middle of a round. The round completes or restarts, and the model stays finite.
- Run a membership-inference attack against the final model and include its result in the risk statement.
- Each data owner's legal and security teams sign the statement of residual leakage.

## References

- [Flower: upgrade to the Message API](https://flower.ai/docs/framework/how-to-upgrade-to-message-api.html)
- [Flower: differential privacy](https://flower.ai/docs/framework/how-to-use-differential-privacy.html)
- [McMahan et al., communication-efficient learning](https://arxiv.org/abs/1602.05629)
- [Kairouz et al., advances and open problems](https://arxiv.org/abs/1912.04977)
