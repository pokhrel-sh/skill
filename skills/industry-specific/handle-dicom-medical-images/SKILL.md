---
name: handle-dicom-medical-images
description: Load, order, scale, display and transmit DICOM images correctly with pydicom or a DICOMweb client. Use when CT values look wrong, X-rays appear inverted, slices stack in the wrong order, measurements are off, pixel_array raises a missing decoder error, or a PACS rejects a store. Not for removing patient identity; see deidentify-health-records.
license: MIT
metadata:
  subcategory: healthcare
  technologies: python, pydicom, dicom, dicomweb
  stage: implement
  level: senior
  environment: medical imaging
  tools: pydicom, dcmtk
  outputs: volume loader, display pipeline, store and retrieve client
  related: deidentify-health-records, engineer-for-hipaa-safeguards, preprocess-images-without-artifacts, train-semantic-segmentation, exchange-health-data-with-fhir
  version: '1.0'
  provenance: original
---

# Handle DICOM medical images

End state: voxels carry physical units and patient-space geometry, display matches a reference viewer, and stored objects survive a round trip.

Software used for diagnosis or treatment may be a regulated medical device (FDA in the US, Regulation (EU) 2017/745 in the EU). Get a regulatory assessment before clinical use. Label prototypes as not for diagnostic use.

## Workflow

1. **Group by `SeriesInstanceUID`, then check consistency** of `ImageOrientationPatient`, `PixelSpacing`, `Rows` and `Columns`. One series may contain a scout image or two orientations.
2. **Sort slices by geometry.** Project `ImagePositionPatient` onto the slice normal. `InstanceNumber`, file name and `SliceLocation` are all unreliable, and the last is optional.
3. **Compute spacing from positions**, not `SliceThickness`, which describes the reconstructed slab and may overlap or leave gaps. Unequal steps mean missing slices; stop rather than interpolate silently.
4. **Convert stored values to units, then window for display:**

   ```python
   import numpy as np
   import pydicom
   from pydicom.pixels import apply_rescale, apply_windowing

   def load_series(paths):
       ds = [pydicom.dcmread(p) for p in paths]
       r, c = np.array(ds[0].ImageOrientationPatient, float).reshape(2, 3)
       normal = np.cross(r, c)
       ds.sort(key=lambda d: float(np.dot(normal, np.array(d.ImagePositionPatient, float))))
       z = [float(np.dot(normal, np.array(d.ImagePositionPatient, float))) for d in ds]
       steps = np.diff(z)
       if len(steps) and not np.allclose(steps, steps[0], atol=0.01):
           raise ValueError("missing or duplicate slices")
       return np.stack([apply_rescale(d.pixel_array, d) for d in ds]), ds

   def for_display(d):
       shown = apply_windowing(apply_rescale(d.pixel_array, d), d)
       return shown.max() - shown if d.PhotometricInterpretation == "MONOCHROME1" else shown
   ```

5. **Read the transfer syntax before the pixels.** `ds.file_meta.TransferSyntaxUID` says whether JPEG 2000, JPEG-LS or RLE data needs an extra decoder package. The error names the plugins to install.
6. **For transport, negotiate:** a C-STORE succeeds only if the PACS accepts that SOP class with that transfer syntax. Confirm with C-ECHO, then inspect the association rejection reason. A stored success is not archive responsibility; ask for storage commitment before deleting the local copy.

## Pitfalls

- `PixelSpacing` is row spacing then column spacing, meaning vertical first. Swapping them distorts only non-square pixels, so it hides until one scanner.
- In plain X-ray, `ImagerPixelSpacing` is measured at the detector. Measurements on it are magnified.
- `PixelRepresentation` 1 means signed. Casting to unsigned turns air at -1000 HU into a huge bright value, and CT padding values may lie outside the valid range.
- Enhanced multi-frame objects keep position, orientation and rescale in per-frame functional groups. Top-level attributes are missing, and code using them crashes or defaults.
- Window presets differ per slice in some MR series. Normalising each slice separately makes a volume flicker.
- PET stored values are not standardised uptake values. That conversion needs weight, dose and decay timing.
- Converting to PNG or 8-bit JPEG discards range and geometry. Keep the original object.

## Verify

- Air reads near -1000 HU and water near 0 in a CT phantom.
- Open the same series in an established viewer and compare orientation labels, a measured distance and three voxel values.
- Shuffle the file list; the loaded volume hash is unchanged.
- Remove one middle slice and confirm the loader refuses.
- Send an object to a test PACS, retrieve it and compare pixel data and UIDs.

## References

- [DICOM PS3.3 Image Plane module](https://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_C.7.6.2.html)
- [DICOM PS3.3 VOI LUT module](https://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_C.11.2.html)
- [pydicom pixel processing functions](https://pydicom.github.io/pydicom/stable/reference/pixels.processing.html)
