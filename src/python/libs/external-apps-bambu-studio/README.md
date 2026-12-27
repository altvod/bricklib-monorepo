# bricklib-external-apps-bambu-studio

The `bambu-studio` plugin uses the macOS desktop installation to generate a
3MF project and open it in a fresh instance. Select a system printer in Bambu
Studio before use. The plugin reads the saved printer and uses its default process.
Optional host environment overrides are `BRICKLIB_BAMBU_STUDIO_PATH` (app bundle)
and `BRICKLIB_BAMBU_PRINTER` (exact system printer preset including nozzle).

The plugin matches BambuLab vendor material IDs against the installed filament
color catalog, then selects a compatible preset with the same filament ID.
Repeated preset and color pairs share a slot. Bare geometry uses the printer
default. Unmatched materials use that default with a warning.

The CLI receives numbered STL files and an assembly list. A multi-part brick
stays together. Assembled compositions occupy one group. Check the build volume,
orientation, supports and physical spool mapping in the slicer. There is no
automatic slicing or printing. Intermediate inputs expire after conversion.
The plugin removes project copies older than a day on the next launch.
Use Save As to keep a permanent copy.

See [native startup](../../../../infra/native/README.md), [Docker startup](../../../../infra/docker/README.md) and
[the interface](../external-apps/README.md). Run `just test-python` from the root.
