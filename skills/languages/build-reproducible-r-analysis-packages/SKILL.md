---
name: build-reproducible-r-analysis-packages
description: Structure an R analysis as a package with locked dependencies, controlled randomness and a pipeline, so that another machine gives the same numbers years later. Use when results differ between laptops or R versions, renv::restore fails to compile old packages, parallel code ignores set.seed, scripts depend on setwd or a saved workspace, or R CMD check complains about global variables.
license: MIT
metadata:
  subcategory: numeric
  technologies: r, renv, targets, testthat
  stage: implement
  level: mid
  environment: any
  tools: r, renv, targets, testthat
  outputs: analysis package, renv lockfile, pipeline definition, regression tests
  related: make-scientific-code-reproducible, manage-random-streams-reproducibly, build-computational-notebooks, port-matlab-code-to-python
  version: '1.0'
  provenance: original
---

# Build reproducible R analysis packages

End state: a clean machine clones the repository, runs two commands and gets the same tables, and the remaining tolerance is written down.

## Workflow

1. **Work from a clean session.** Run everything with `Rscript --vanilla`, and turn off saving and restoring `.RData` in the IDE. A hidden object in a restored workspace is the most common reason that a script works for its author only.
2. **Use the package layout for functions**: `R/` for functions, `DESCRIPTION` for dependencies, `tests/testthat/` for tests, `inst/` or `analysis/` for reports. Remove `library()` and `source()` from `R/`, call `pkg::fun()`, and load with `devtools::load_all()`. Data paths go through `here::here()`, never `setwd()`.
3. **Lock packages with a dated repository.**

   ```r
   options(repos = c(CRAN = "https://packagemanager.posit.co/cran/2026-06-01"))
   renv::init()
   renv::snapshot()
   ```

   A dated snapshot also serves binaries for that date on common Linux distributions. Without it, a restore two years later compiles old sources against a new compiler, and fails.
4. **Pin what `renv` does not.** The lockfile records the R version but does not install it, and system libraries (GDAL, BLAS, ICU) are not covered. Record them in a container image with a fixed `rocker/r-ver` tag, or in the README with `sessionInfo()` output, which names the BLAS in use.
5. **Control randomness completely.**

   ```r
   RNGkind("L'Ecuyer-CMRG", sample.kind = "Rejection")
   set.seed(20260601)
   ```

   With the default Mersenne Twister, `parallel::mclapply` ignores `set.seed`: every run gives different numbers. With L'Ecuyer streams it repeats. PSOCK clusters need `clusterSetRNGStream()`, and `future` needs `future.seed = TRUE`.
6. **Describe the steps as a pipeline** with `targets`. `tar_make()` runs each target in a fresh process and reruns only what changed. `tar_visnetwork()` shows outdated steps before you trust a figure.
7. **Test the numbers.** Store key estimates as fixtures and compare with `expect_equal(tolerance = 1e-6)`, not with exact equality.

## Pitfalls

- **`sample()` changed in R 3.6.0.** The same seed gives different draws before and after. To reproduce an older paper use `sample.kind = "Rounding"`.
- **Sort order depends on the locale.** `sort(c("b","A","a","B"))` differs between `C` and `en_US`, which changes factor levels, the reference category and hence the coefficients. `R CMD check` uses `C`, your console does not. Set levels explicitly, or use `sort(method = "radix")`.
- **`as.numeric(factor(c(10, 20)))` gives 1 and 2.** Convert through `as.character`.
- **`$` on a list matches partial names.** `x$val` silently returns `x$value`. Set `options(warnPartialMatchDollar = TRUE)`.
- **`1:length(x)` with an empty `x`** iterates over 1 and 0. Use `seq_along`.
- **"No visible binding for global variable"** from tidyverse code is resolved with `.data$col`, not by suppressing the check, because the same note also reveals real typos.
- **Multithreaded BLAS** changes the last digits between machines. Fix the thread count for the final run, and publish a tolerance.

## Verify

- Build in a container without your home directory, then `renv::restore()` and `targets::tar_make()`. Compare the output tables by checksum or within tolerance.
- `renv::status()` reports no differences, and CI runs it.
- `R CMD check --no-manual` ends without errors or warnings.
- Run the pipeline twice from scratch, with different worker counts. The results agree.

## References

- [renv introduction](https://rstudio.github.io/renv/articles/renv.html)
- [targets user manual](https://books.ropensci.org/targets/)
- [Writing R Extensions](https://cran.r-project.org/doc/manuals/r-release/R-exts.html)
- [R: random number generation](https://stat.ethz.ch/R-manual/R-devel/library/base/html/Random.html)
