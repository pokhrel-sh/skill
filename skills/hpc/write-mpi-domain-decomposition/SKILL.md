---
name: write-mpi-domain-decomposition
description: Split a structured grid across MPI ranks with Cartesian topologies, subarray datatypes and halo exchange, including corners, uneven sizes and parallel output. Use when parallelising a stencil or PDE solver, when results change with the number of ranks, or when seams appear at subdomain borders. Not for hiding exchange cost; see overlap-mpi-communication.
license: MIT
metadata:
  subcategory: distributed
  technologies: mpi, c, c++, fortran
  stage: implement
  level: senior
  environment: linux cluster
  tools: mpirun
  outputs: decomposition module, halo exchange, rank-invariance tests
  related: overlap-mpi-communication, debug-mpi-hangs, measure-parallel-scaling, checkpoint-long-running-jobs, solve-large-sparse-linear-systems
  version: '1.0'
  provenance: original
---

# Write an MPI domain decomposition

End state: a solver whose fields are identical for any rank count (apart from reductions), with halo code tested separately from physics.

## Workflow

1. **Choose the shape by surface area.** On a cube, 3D blocks send fewer cells than slabs beyond about 5 ranks, but slabs need only two neighbours and simpler code, so they can still win at low counts. Estimate halo cells ÷ owned cells; above roughly 10 to 20%, communication will dominate strong scaling.
2. **Create the topology.** Initialise `dims` to zero: `MPI_Dims_create` treats positive entries as fixed, and uninitialised values fail in confusing ways. It balances factors of the rank count only and knows nothing about your grid's proportions, so for an elongated domain pick the factorisation with the least surface yourself.

   ```c
   int dims[3] = {0, 0, 0}, periods[3] = {1, 1, 0}, lo, hi;
   MPI_Comm cart;
   MPI_Dims_create(nranks, 3, dims);
   MPI_Cart_create(MPI_COMM_WORLD, 3, dims, periods, 1, &cart);
   MPI_Comm_rank(cart, &rank);              /* may differ from the world rank */
   MPI_Cart_shift(cart, 0, 1, &lo, &hi);    /* MPI_PROC_NULL at open borders */
   ```

3. **Distribute remainders with one formula** used everywhere: `start(r) = floor(r * N / P)`. Never let each module compute its own ranges.
4. **Store owned cells plus a halo of the stencil's radius**, and keep global-to-local index conversion in one function.
5. **Describe faces with `MPI_Type_create_subarray`**, one send and one receive type per side, and commit them.
6. **Exchange one dimension after another, with faces that include halo cells already received.** This fills edges and corners without the 20 diagonal messages. The exchanges must then be sequential by dimension.
7. **Treat `MPI_PROC_NULL` as normal.** Sends and receives to it complete immediately, so borders need no special case in the exchange. Physical boundary conditions are applied afterwards, only on ranks at the edge.
8. **Write output through `MPI_File_set_view`** with the global subarray type, or parallel HDF5. One file per rank becomes unusable at scale and ties a restart to the rank count.

## Pitfalls

- **A periodic dimension with two ranks** has the same neighbour on both sides. If both directions share a tag, messages swap sides. Use a tag per direction.
- **A periodic dimension with one rank** sends to itself; blocking send then receive can deadlock there. Use nonblocking calls or `MPI_Sendrecv`.
- **Diagonal stencil terms with face-only halos** cause errors only near block corners, which look like physics problems.
- **Halo wider than the owned block** happens at high rank counts on coarse multigrid levels. Check it at start-up and abort with a message.
- **32-bit counts** overflow with large faces of large types. Use derived datatypes, or the `_c` functions of MPI 4.

## Verify

- Halo test without physics: fill owned cells with their global index, exchange, and check that every halo cell holds the expected index. Run it for 1, 2, 3, 8 and 12 ranks, periodic and open.
- Bitwise comparison of the field after 10 steps between 1 and N ranks. Only code with global reductions may differ, and then only by rounding.
- Print the smallest and largest owned cell count; their ratio bounds the achievable efficiency.
- Time exchange and compute separately, per rank, before optimising either.

## References

- [MPI_Dims_create](https://docs.open-mpi.org/en/main/man-openmpi/man3/MPI_Dims_create.3.html)
- [MPI_Type_create_subarray](https://docs.open-mpi.org/en/main/man-openmpi/man3/MPI_Type_create_subarray.3.html)
- [MPI 4.1 standard (PDF)](https://www.mpi-forum.org/docs/mpi-4.1/mpi41-report.pdf)
