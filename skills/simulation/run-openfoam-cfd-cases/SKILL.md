---
name: run-openfoam-cfd-cases
description: Set up, run and post-process OpenFOAM cases with a checked mesh, bounded schemes, correct y+ and convergence judged on forces rather than residuals. Use when a case crashes with a floating point exception, continuity errors grow, residuals flatten, checkMesh reports non-orthogonal faces, pressure values look about a thousand times too small, or simpleFoam is missing in new versions. Not for writing a solver, see simulate-fluids-with-sph-or-grid.
license: MIT
metadata:
  subcategory: physics
  technologies: openfoam, paraview
  stage: operate
  level: mid
  environment: linux
  tools: openfoam, paraview
  outputs: case directory, mesh report, monitored forces, grid-convergence table
  related: verify-and-validate-simulations, simulate-fluids-with-sph-or-grid, write-slurm-job-scripts, visualize-scientific-data
  version: '1.0'
  provenance: original
---

# Run OpenFOAM CFD cases

End state: a case whose integral quantities have settled, whose mesh supports the turbulence model used, and whose uncertainty is known from at least three meshes.

## Discover which OpenFOAM it is

Two lines of releases differ in commands. Foundation versions (11, 12, 13) run solver *modules*: `foamRun -solver incompressibleFluid`, with `foamPostProcess`. The openfoam.com versions (`v2412` style) keep applications such as `simpleFoam` and `postProcess`. Tutorials copied across lines fail with missing dictionary entries. Commands below use the Foundation form.

## Workflow

1. **Copy the nearest tutorial** from `$FOAM_TUTORIALS` and change one thing at a time.
2. **Check the mesh and read the numbers**, not only "Mesh OK":

   ```bash
   checkMesh -allGeometry -allTopology | tee log.checkMesh
   ```

   The default flags are non-orthogonality above 70 degrees and skewness above 4. Below about 70 use `corrected` Laplacian schemes, adding one or two `nNonOrthogonalCorrectors` as it climbs; above that, use `limited 0.5` or fix the mesh.
3. **Match wall treatment to y+.** Wall functions want the first cell centre at roughly 30 to 300; a resolved low-Reynolds model wants about 1. Between them neither is accurate. Measure after a first run:

   ```bash
   foamPostProcess -solver incompressibleFluid -func yPlus -latestTime
   ```

4. **Start robust, finish accurate.** Begin with first-order `bounded Gauss upwind`, then restart with `bounded Gauss linearUpwind grad(U)`. Report nothing from the upwind stage. The `bounded` prefix belongs in steady cases only.
5. **Initialise** with `potentialFoam` for external flow.
6. **Monitor what you will report**: add `forceCoeffsIncompressible` or `patchFlowRate` to `functions` in `controlDict`, and stop when that value is flat over several hundred iterations.
7. **Run in parallel** with `decomposePar`, `mpirun -np 8 foamRun -parallel`, then `reconstructPar -latestTime`. Beyond roughly 10,000 to 50,000 cells per core, adding cores usually stops helping.

## Pitfalls

- **Kinematic pressure.** Incompressible solvers use `p/rho` in m²/s². Multiply by density before quoting pascals. This is the "a thousand times too small" symptom for water.
- **Residuals below the control value are not convergence.** Tutorial `residualControl` values such as 1e-2 for `p` stop the run early.
- **Restart ignored.** `startFrom startTime` with `startTime 0` begins again; use `latestTime`.
- **Backflow at the outlet** with `zeroGradient` velocity diverges. Use `inletOutlet`, or move the outlet downstream.
- **Transient Courant number.** Set `adjustTimeStep yes` with `maxCo`; keep it below 1 for time-accurate PISO.
- **Coefficients off by a constant factor** come from `Aref`, `lRef` or `magUInf` left at tutorial values, or a half model with full area.
- **Floating point exception on the first iterations** is most often a zero initial `k`, `epsilon` or `omega`, or a patch name that matches no boundary entry.

## Verify

- **Laminar plane channel**: developed pressure gradient `12*mu*U/h²` for mean velocity `U` and gap `h`, centreline velocity `1.5*U`. A pipe gives `32*mu*U/D²`.
- **Mass balance**: `foamPostProcess -func "patchFlowRate(patch=outlet)"` against the inlet; the net should be below about 0.1% of the inflow.
- **Force balance** in a channel: wall shear times area equals pressure drop times cross-section.
- Three meshes, refined by a constant ratio, with drag or pressure drop tabulated and extrapolated. For wall functions, refine only while y+ stays in range.
- Look at the field in ParaView with cell data, not smoothed point data, before trusting a table.

## References

- [OpenFOAM v13 user guide](https://doc.cfd.direct/openfoam/user-guide-v13/)
- [Command-line post-processing](https://doc.cfd.direct/openfoam/user-guide-v13/post-processing-cli)
- [pitzDailySteady tutorial](https://github.com/OpenFOAM/OpenFOAM-13/tree/master/tutorials/incompressibleFluid/pitzDailySteady)
- [checkMesh source with thresholds](https://github.com/OpenFOAM/OpenFOAM-13/blob/master/applications/utilities/mesh/manipulation/checkMesh/checkMesh.C)
