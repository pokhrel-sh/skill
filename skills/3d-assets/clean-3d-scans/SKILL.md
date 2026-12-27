---
name: clean-3d-scans
description: Convert noisy point clouds and scan meshes into accurate, watertight or clearly bounded surfaces without smoothing away real features. Use when a LiDAR or structured-light scan has floating debris, double walls, bubbles over holes, spiky edges, or misaligned passes. Not for damaged hand-made meshes; see clean-broken-meshes.
license: MIT
metadata:
  subcategory: capture
  technologies: open3d, cloudcompare, python
  stage: implement
  level: mid
  environment: python 3
  tools: open3d, cloudcompare
  outputs: registered cloud, cleaned mesh, deviation map
  related: clean-broken-meshes, reconstruct-assets-with-photogrammetry, retopologize-high-poly-meshes, prepare-meshes-for-3d-printing, tune-lidar-and-visual-slam
  version: '1.0'
  provenance: original
---

# Clean 3D scans

Work on points before meshing. A stray point removed early costs a click; the same point after meshing is a spike with neighbours.

## Discover

- Learn the scanner's stated accuracy and the point spacing. They set every tolerance below. Smoothing by less than the noise does nothing; smoothing by several times more deletes features.
- Ask what the mesh is for. Measurement forbids invented surface; a game prop welcomes it.

## Workflow

1. **Keep the raw scans read-only**, with units and coordinate system noted.
2. **Register passes.** Coarse alignment by targets or features, then point-to-plane ICP with a maximum correspondence distance that shrinks from about 10 to 2 times the point spacing. ICP from a poor start converges confidently to the wrong place.
3. **Resolve double walls before merging.** They come from drift or misregistration. Averaging two walls 2 cm apart gives a wall in neither position.
4. **Remove outliers, then even out density:**

   ```python
   import open3d as o3d

   cloud = o3d.io.read_point_cloud("scan.ply")
   cloud, kept = cloud.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
   cloud = cloud.voxel_down_sample(voxel_size=0.005)
   ```

   Save the rejected points as their own file and look at them. If they outline real edges or railings, loosen the ratio.
5. **Estimate and orient normals.** Orient toward the known scanner positions if you have them. Guesswork from neighbours flips on thin parts.
6. **Choose the mesher** from the table, then trim invented surface.
7. **Denoise gently** with a feature-preserving filter, two or three passes, watching a sharp corner.
8. **Fill holes by size.** Small ones automatically, medium ones with curvature-aware patches, large ones left open or modelled and labelled as such.

## Decisions

| Mesher | Choose when | Cost |
|---|---|---|
| Screened Poisson | Closed objects, noisy but dense points | Always closes the surface, so it invents skins across openings |
| Ball pivoting | Clean, evenly spaced points; openings must stay open | Leaves holes where spacing varies |
| Primitive fitting | Walls, pipes, floors | Ignores deformation that may matter |

## Pitfalls

- **Poisson bubbles look plausible.** Remove vertices in the lowest few percent of the returned density values, then inspect doorways and the underside.
- **Raising Poisson depth reproduces noise.** Each extra level doubles resolution per axis; stop when cell size reaches the scanner's noise.
- **Laplacian smoothing shrinks** objects. Use Taubin or bilateral normal filtering when dimensions matter.
- **Mixed-edge points**, where a beam hits two depths, form veils behind silhouettes. Filter by the angle between the ray and the surface normal.
- **Mirrors and glass** create rooms that do not exist. Delete them by hand.

## Verify

- Compute signed distances from the raw cloud to the final mesh. Report the 50th and 95th percentile and view it as a colour map; errors should look random, not follow features.
- Measure three known dimensions, one along each axis.
- Render clay from all sides plus inside views, in raking light. Ripples and doubled layers are easiest to see edge-on.
- Mark filled areas in a separate colour so later users know which surface was never measured.

## References

- [Open3D outlier removal](https://www.open3d.org/docs/release/tutorial/geometry/pointcloud_outlier_removal.html)
- [Open3D surface reconstruction](https://www.open3d.org/docs/release/tutorial/geometry/surface_reconstruction.html)
- [PyMeshLab documentation](https://pymeshlab.readthedocs.io/en/latest/)
