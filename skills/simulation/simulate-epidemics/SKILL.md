---
name: simulate-epidemics
description: Build compartmental or stochastic epidemic models with the right waiting times, seeding and reporting process, and check them against final-size and extinction results. Use when an SEIR model predicts too fast a peak, R0 from growth rate disagrees with the model, small outbreaks never die out, results change with a one-day step, or cases are fitted as if they were infections. Not for general agent rules, see build-agent-based-models.
license: MIT
metadata:
  subcategory: applied
  technologies: python, scipy, r
  stage: design
  level: senior
  environment: any
  tools: scipy
  outputs: epidemic model, parameter provenance table, analytic checks, projection with uncertainty
  related: build-agent-based-models, calibrate-simulation-parameters, build-system-dynamics-models, quantify-simulation-uncertainty, choose-ode-solvers
  version: '1.0'
  provenance: original
---

# Simulate epidemics

End state: a model whose growth, final size and extinction behaviour match theory, whose outputs pass through an explicit observation process, and whose projections are labelled as conditional scenarios.

Results that inform public-health or clinical decisions need review by a qualified epidemiologist before use.

## Workflow

1. **Choose determinism by numbers infected.** Below roughly 100 current infections, or for elimination questions, use a stochastic model. Deterministic equations let 0.01 of a person restart an epidemic.
2. **Set waiting-time shapes, not only means.** A single compartment implies an exponential duration, whose most likely value is zero. Chain `k` stages at rate `k * gamma` for a realistic infectious or latent period. This changes both growth and extinction.
3. **Derive transmission from what was measured.** Given growth rate `r`:

   | Structure | R0 from growth rate |
   |---|---|
   | SIR, exponential infectious period | `1 + r/gamma` |
   | SEIR, both exponential | `(1 + r/sigma) * (1 + r/gamma)` |
   | Any generation-interval density `g` | `1 / integral(exp(-r*a) * g(a) da)` |

   Using the SIR line for a disease with a long latent period understates R0.
4. **Fix the mixing term.** Frequency-dependent `beta*S*I/N` keeps R0 independent of population; density-dependent `beta*S*I` does not. Changing the population size without knowing which one is coded is a classic silent error.
5. **Balance contact matrices** so contacts from group `i` to `j` equal those from `j` to `i` in total. R0 is the largest eigenvalue of the next-generation matrix, not an average of its rows.
6. **Add an observation layer**: infections, then a delay distribution, then an ascertainment fraction, then weekday effects and overdispersed noise. Fit reported cases through it.

## Pitfalls

- **One-day Euler steps.** For R0 = 2 with a 5-day infectious period, `dt = 1` day gave a peak 5% higher and about 4 days later than a fine step. Use an ODE solver, or exit probabilities `1 - exp(-rate*dt)` in discrete-time stochastic models.
- **Averages from runs that mix fizzles and outbreaks** describe neither. Report the extinction probability, then statistics conditional on take-off.
- **Superspreading ignored.** With negative-binomial offspring and small dispersion `k`, most introductions die out even when R0 is well above 1, and the rest explode. A Poisson model misses both.
- **R0 and fixed-interval doubling times fitted after control measures began** estimate the effective number at that time.
- **Fitting cumulative counts.** Errors accumulate and become strongly correlated, giving absurdly narrow intervals. Fit incidence.
- **Ascertainment and transmission are confounded** in early growth. Case counts alone identify `r`, not the size of the epidemic; bring serology, hospital admissions or deaths.
- **Death ratios from ongoing outbreaks** without delay correction are too low during growth.

## Verify

- **Final size**: a closed, well-mixed epidemic satisfies `z = 1 - exp(-R0*z)`. R0 = 2 gives 0.797, regardless of latent period or infectious-period shape.
- **Peak condition**: in the deterministic SIR, prevalence peaks when the susceptible fraction equals `1/R0`.
- **Early phase**: the log of incidence rises linearly at the rate predicted by the table.
- **Extinction from one case**, R0 = 2: probability 0.50 with exponential infectious periods, about 0.25 with ten Erlang stages, 0.20 with fixed duration. Simulate 4,000 introductions.
- Compartment totals equal `N` at every step, with births and deaths off, and no compartment is negative.
- With transmission set to zero, infections decay at the recovery rate only.

## References

- [Wallinga and Lipsitch, generation intervals and reproductive numbers](https://pubmed.ncbi.nlm.nih.gov/17476782/)
- [Lloyd-Smith et al., superspreading and individual variation](https://pubmed.ncbi.nlm.nih.gov/16292310/)
