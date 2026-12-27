---
name: solve-large-sparse-linear-systems
description: Solve sparse systems with the right factorisation or a preconditioned Krylov method, and read the true residual rather than the solver's word. Use when spsolve runs out of memory, CG or GMRES stagnates, iteration counts climb as the mesh is refined, scipy returns a nonzero info, or PETSc reports convergence but the answer is wrong. Not for dense conditioning issues, see ensure-numerical-stability.
license: MIT
metadata:
  subcategory: numerics
  technologies: python, scipy, petsc, c++
  stage: optimize
  level: senior
  environment: any
  tools: scipy, pyamg, petsc
  outputs: solver and preconditioner choice, residual history, scaling table
  related: solve-pdes-with-finite-elements, solve-pdes-with-finite-differences, ensure-numerical-stability, write-mpi-domain-decomposition, benchmark-numerical-kernels-rigorously
  version: '1.0'
  provenance: original
---

# Solve large sparse linear systems

End state: a method chosen from the matrix's structure, iteration counts that stay nearly flat under refinement, and an explicitly computed final residual.

## Workflow

1. **Characterise the matrix**: symmetric? definite? size and nonzeros per row? how many right-hand sides with the same matrix? The answers decide almost everything.
2. **Try a direct solver first** in 2D up to around a million unknowns, or for many right-hand sides. In 3D, fill grows roughly like `n**(4/3)`, so memory runs out far earlier.
3. **Give the ordering the structure.** SciPy's `splu` and `spsolve` default to `COLAMD`, which suits unsymmetric matrices. On a 300 by 300 five-point Laplacian, `permc_spec="MMD_AT_PLUS_A"` cut the factor from 8.9 to 5.0 million nonzeros.
4. **Otherwise choose Krylov plus preconditioner:**

   | Matrix | Method | Preconditioner to start with |
   |---|---|---|
   | Symmetric positive definite, elliptic | CG | Algebraic multigrid |
   | Symmetric indefinite | MINRES | Must itself be positive definite |
   | Unsymmetric, mild advection | GMRES or BiCGStab | ILU, then multigrid |
   | Saddle point (Stokes, contact) | FGMRES or MINRES | Block with a Schur complement approximation |
   | Preconditioner varies between iterations | FGMRES | Any; plain CG and GMRES are invalid |

5. **Set tolerances relative to discretisation error.** Solving to 1e-12 on a mesh with 1% error is wasted work; inside Newton, use loose early solves.
6. **Print the residual you computed yourself**: `norm(b - A @ x) / norm(b)`.

```python
import numpy as np
import pyamg
from scipy.sparse.linalg import cg

A = pyamg.gallery.poisson((300, 300), format="csr")
b = np.ones(A.shape[0])
M = pyamg.smoothed_aggregation_solver(A).aspreconditioner()
x, info = cg(A, b, rtol=1e-10, M=M)
assert info == 0, info
print(np.linalg.norm(b - A @ x) / np.linalg.norm(b))
```

On this problem plain CG needs about 626 iterations for the same tolerance and the multigrid version 13.

## Pitfalls

- **SciPy does not raise when it fails.** `info > 0` means the iteration cap was reached, and `x` is still returned. The default `rtol` is 1e-5, and the old `tol` argument is gone since 1.14.
- **PETSc's default test uses the preconditioned residual** for left-preconditioned methods. A poor or badly scaled preconditioner makes it small while the true residual is not. Run with `-ksp_monitor_true_residual -ksp_converged_reason -ksp_view`.
- **Zeroing Dirichlet rows but not columns** makes a symmetric matrix unsymmetric, and CG then stalls or wanders. Eliminate both and correct the right-hand side.
- **GMRES restarts** (30 by default in PETSc) can stagnate completely. Raise the restart length before blaming the preconditioner.
- **Elasticity with multigrid** needs the rigid-body modes supplied as near-null-space vectors. Without them iteration counts grow with the mesh.
- **Pure Neumann systems are singular.** Attach the constant null space and project the right-hand side; pinning one node works, but worsens conditioning.
- **Parallel ILU is block-local.** The preconditioner weakens as ranks are added, so iteration count depends on the process count.
- **32-bit indices** overflow once a factor has more than about 2.1 billion nonzeros, with errors that read like memory corruption.

## Verify

- Manufacture the answer: pick `x_true`, set `b = A @ x_true`, and compare. A small residual with a large error reports conditioning, not a bug.
- The five-point Laplacian on an `n` by `n` interior grid has known eigenvalues, `4 - 2cos(iπ/(n+1)) - 2cos(jπ/(n+1))`. Unpreconditioned CG iterations should roughly double as `n` doubles.
- Double the mesh three times and tabulate iterations and memory. A good multigrid set-up changes by a few iterations.
- Check symmetry numerically: `abs(A - A.T).max()` before using CG.

## References

- [PETSc KSP manual chapter](https://petsc.org/release/manual/ksp/)
- [SciPy conjugate gradient](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.cg.html)
- [SciPy splu options](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.splu.html)
- [PyAMG](https://github.com/pyamg/pyamg)
