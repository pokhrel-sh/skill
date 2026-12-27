---
name: choose-optimization-algorithms
description: Match an optimisation problem to a solver class by structure, derivatives, noise and evaluation cost, then check that the reported optimum is one. Use when minimize returns the starting point, a solver says converged at a poor value, a MIP gap will not close, tuning uses a genetic algorithm by default, or gradients come from a noisy simulator. Not for fitting a simulator to data, see calibrate-simulation-parameters.
license: MIT
metadata:
  subcategory: numerics
  technologies: python, scipy, highs, ipopt, or-tools
  stage: design
  level: mid
  environment: any
  tools: scipy, highs, ipopt, or-tools
  outputs: problem classification, solver choice, optimality evidence
  related: calibrate-simulation-parameters, solve-vehicle-routing-problems, ensure-numerical-stability, solve-large-sparse-linear-systems
  version: '1.0'
  provenance: original
---

# Choose optimisation algorithms

End state: the problem is written in the most structured form it admits, the solver exploits that structure, and there is evidence of optimality beyond a success flag.

## Workflow

1. **Try to reformulate before choosing.** Absolute values, maxima and piecewise-linear costs become linear programs with extra variables. Products of a binary and a bounded variable become linear constraints. A linear or convex model gives a global answer *and* a proof, which no heuristic can.
2. **Classify by the first row that fits:**

   | Structure | Start with |
   |---|---|
   | Linear, continuous or mixed-integer | HiGHS (`scipy.optimize.milp`, `linprog`) |
   | Convex with cones or norms | CVXPY with a conic solver |
   | Scheduling, assignment, logic, all-integer | OR-Tools CP-SAT |
   | Sum of squared residuals | `least_squares`, never a scalarised `minimize` |
   | Smooth, constrained, many variables | IPOPT with exact derivatives |
   | Smooth, unconstrained or bounds only | L-BFGS-B with exact gradients |
   | Expensive black box, up to about 20 parameters | Bayesian optimisation |
   | Noisy or rugged black box, cheap enough for thousands of calls | CMA-ES |
   | Many local minima, smooth | Multistart of a local method |

3. **Scale variables and constraints to order 1.** Mixed magnitudes are the usual reason for tiny useless steps. For `least_squares`, set `x_scale`.
4. **Get gradients by automatic differentiation or an adjoint** and check them against differences: `scipy.optimize.check_grad`, or IPOPT's `derivative_test first-order`.
5. **Run from at least ten starts** when convexity is not proven, and report the spread of final values.

## Pitfalls

- **Finite differences on a noisy function.** SciPy's default relative step is about 1.5e-8. If the objective comes from an adaptive ODE solver or Monte Carlo, that difference is pure noise, and the optimiser stops at once with `success=True`. Enlarge `eps` or `diff_step` beyond the noise, freeze the random numbers, or use a derivative-free method.
- **The integer solver finished, but not at the optimum.** HiGHS stops at a relative gap of 1e-4 by default. On a billion-dollar model that is 100,000. Set `mip_rel_gap` and always log the bound next to the objective.
- **Big-M constants copied as 1e6.** With integrality tolerance 1e-6, a "zero" binary can leak one unit through the constraint, and the relaxation is useless. Derive M from actual variable bounds, per constraint.
- **CP-SAT accepts integers only.** Scale costs and round deliberately. Scaling too far risks overflow, and coefficients with a large common spread slow the search.
- **Penalty terms for constraints** make the problem ill-conditioned as the weight rises, and the answer still violates slightly. Use the solver's native constraints.
- **Hard `if` branches, `round` and `min` in the objective** make gradients zero or undefined. Gradient methods then stop on plateaus.
- **Comparing heuristics by best-of-one.** Plot the best value against evaluations as medians over seeds with equal budgets, and include random search as a baseline.

## Verify

- Known minima: Rosenbrock at all ones with value 0 for local smooth methods; Rastrigin at the origin for global ones, where a local method started at random should *fail*.
- First-order conditions at the answer: gradient of the Lagrangian near zero relative to its terms, constraints satisfied, multipliers with the right sign and complementary slackness.
- For linear programs, primal and dual objectives agree. That is a certificate independent of the solver's status.
- Perturb the result along random feasible directions. No improvement larger than the tolerance appears.
- Solve a small instance by brute force and compare the integer solution exactly.

## References

- [SciPy optimisation reference](https://docs.scipy.org/doc/scipy/reference/optimize.html)
- [HiGHS options](https://ergo-code.github.io/HiGHS/dev/options/definitions/)
- [IPOPT options](https://coin-or.github.io/Ipopt/OPTIONS.html)
- [OR-Tools CP-SAT](https://developers.google.com/optimization/cp/cp_solver)
