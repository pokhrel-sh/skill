---
name: containerize-hpc-workloads
description: Package HPC applications with Apptainer so MPI, GPUs and fast interconnects still work under a batch scheduler. Use when every rank in a container reports rank 0 of 1, when --nv fails with a GLIBC error, when containerised MPI is far slower than native, or when Python start-up overwhelms the shared filesystem. Not for shrinking web service images; see shrink-container-images.
license: MIT
metadata:
  subcategory: clusters
  technologies: apptainer, singularity, mpi, cuda, slurm
  stage: release
  level: senior
  environment: linux cluster
  tools: apptainer, srun
  outputs: definition file, image, launch command, native versus container benchmark
  related: write-slurm-job-scripts, debug-mpi-hangs, shrink-container-images, harden-container-runtime, operate-slurm-clusters
  version: '1.0'
  provenance: original
---

# Containerise HPC workloads

End state: one immutable image file whose runs match native performance within a few percent and which can be rebuilt from a definition file.

## Discover

- On the cluster: `apptainer --version`, `srun --mpi=list`, the host MPI and its version, the interconnect, and the driver version from `nvidia-smi`.
- Ask whether unprivileged builds are allowed. If not, build elsewhere and copy the image.

## Choose how MPI enters the image

| | Hybrid: MPI inside, matching the host launcher | Bind: host MPI mounted at run time |
|---|---|---|
| Works when | Container and host agree on the process interface (PMIx or PMI2) and compatible versions | Host MPI libraries can run on the container's C library |
| Fabric support | You must install the user-space drivers and transport in the image | Comes from the host |
| Portability | Moves between sites with moderate care | Tied to one site |
| Choose for | Distribution, several clusters | Peak performance on a vendor-tuned system |

The launcher always runs **outside**: `srun --mpi=pmix apptainer exec app.sif ./solver`. Starting `mpirun` inside the image confines the job to one node.

## Workflow

1. **Write a definition file** with pinned base image digest and versions. Do not ship an image made by hand from a writable sandbox.
2. **Build on a machine with room.** Set `APPTAINER_CACHEDIR` and `APPTAINER_TMPDIR` to local disk; the defaults fill home quotas or `/tmp`. An existing Docker image converts with `apptainer build app.sif docker-daemon:app:1.0`.
3. **Compile for the oldest CPU that will run it**, or build one image per architecture. `-march=native` on the build host gives "Illegal instruction" on compute nodes.
4. **GPU**: run with `--nv` (or `--rocm`). The driver libraries come from the host and must not be in the image. The CUDA toolkit in the image has to be supported by the host driver.
5. **Bind data explicitly** with `--bind /scratch/project:/data`, and check that the paths exist on compute nodes.
6. **Test the ladder**: one process, one node with several ranks, two nodes, full scale.

## Symptoms

| Seen | Cause |
|---|---|
| Every rank prints "0 of 1" | Process interface mismatch between launcher and the MPI in the image |
| `GLIBC_2.xx not found` after adding `--nv` | Host driver libraries need a newer C library than the image has; use a newer base |
| Works, but bandwidth is like Ethernet | The image lacks fabric libraries, so MPI fell back to TCP |
| Different results for two users | Home is mounted by default, and packages in `~/.local` shadow those in the image |
| UCX fails between ranks on one node | Known conflict with unprivileged user namespaces; the Apptainer guide suggests restricting `UCX_TLS` |

## Pitfalls

- **Host environment leaks in.** Variables such as `PYTHONPATH` pass through. Use `--cleanenv`, and hand over what you need with `APPTAINERENV_NAME=value`. Scheduler and process-interface variables are then dropped as well, so test multi-rank launches again.
- **`LD_LIBRARY_PATH` from the host is not imported.** Bind-model setups must set it inside.
- **The image is read-only.** Programs that write beside their installation fail; redirect them to a bound path.
- **Unpacking the image to a directory** gives up its best feature. One file replaces tens of thousands of small Python files, so metadata servers see a single open per node.

## Verify

- Compare point-to-point latency and bandwidth inside and outside the image between two nodes. A gap over about 5% in bandwidth means a transport problem.
- Run the application's reference case both ways, comparing runtime and results.
- `apptainer inspect --deffile app.sif` shows the recipe. Store the image checksum with every result.
- Have a colleague with a different home directory run it.

## References

- [Apptainer and MPI applications](https://apptainer.org/docs/user/latest/mpi.html)
- [Apptainer GPU support](https://apptainer.org/docs/user/latest/gpu.html)
- [Apptainer environment and metadata](https://apptainer.org/docs/user/latest/environment_and_metadata.html)
- [Slurm MPI guide](https://slurm.schedmd.com/mpi_guide.html)
