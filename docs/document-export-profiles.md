# Document Export Profiles

Document export profiles are reusable, format-specific export settings. They
live in project-level `document-export-profiles/` files and remain separate from
document configuration because one document can be exported in several ways.

## Standard PDF

```yaml
id: screen-pdf
format: pdf
description: Color-managed PDF for screens and ordinary sharing.
```

Standard PDFs use an explicit sRGB ICC color space. This avoids viewer-dependent
interpretation of otherwise ambiguous PDF RGB values.

## PDF/X-1a:2003

PDF/X-1a profiles require an output intent:

```yaml
id: print-pdf-x1a
format: pdf
conformance: pdf-x-1a-2003
output-intent:
  registered: FOGRA27
```

For a printer-provided CMYK ICC profile:

```yaml
id: printer-pdf-x1a
format: pdf
conformance: pdf-x-1a-2003
output-intent:
  icc-profile: resources/printer-profile.icc
```

`output-intent` must define exactly one of `registered` and `icc-profile`.
Custom ICC profiles must be CMYK profiles and are embedded in the PDF.

PDF/X pages are flattened to CMYK page images. This removes transparency and
live-font conformance concerns. A custom ICC profile performs profile-managed
sRGB-to-CMYK conversion. A registered condition identifies the characterized
printing condition but uses Bricklib's generic CMYK conversion; use a
printer-provided ICC profile when accurate press-specific conversion matters.

## Selection

Select a profile explicitly:

```bash
brickcli project document render instruction-book --export-profile print-pdf-x1a
```

The profile determines the output format. When both `--document-format` and
`--export-profile` are supplied, their formats must match.

Configure defaults per output format in `cli.yaml`:

```yaml
defaults:
  document-export-profiles:
    pdf: screen-pdf
```
