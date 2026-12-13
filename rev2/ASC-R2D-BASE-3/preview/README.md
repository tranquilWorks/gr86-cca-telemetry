# GR86 BASE-3 assembly preview

Open the portable board to inspect both faces of the H2 control assembly. The design board retains its original model references. Those references include external KiCad libraries and simple clearance envelopes, so a stock installation can show missing bodies or plain boxes.

1. Extract **GR86_BASE3_3D_Preview.zip** in full into a new directory. Keep the board beside its **models** directory.
2. Open **GR86_BASE3_VIEW_ONLY.kicad_pcb** in the KiCad PCB Editor. Open **View → 3D Viewer** and enable both SMD and through-hole models. The archive was tested with KiCad 10.0.8.
3. Turn the board over to see USB-C, the antenna connector and the underside capacitors. Use **population.csv** to identify a footprint by reference, side and population. Each modeled row points to its STEP file.

## What is fitted

The preview includes 315 factory positions (130 top and 185 bottom) plus U401, the PA1616D fitted by hand on the top side. Expect U401 to be absent on the board received from the assembler.

All 47 DNP positions, including display connector J705 and display fuse F1101, have no body. The 40 test points, six mounting holes, J201 programming contacts and open SJ301 jumper also remain bare. F1101 pad 1 is on RAW_12V even with the fuse omitted. Keep conductive hardware clear.

## Scope and provenance

The 316 component bodies are illustrative CAD models. Their shapes, markings, heights, polarity graphics and lead details are approximate. No solder fillets are modeled. Verify fit, pin 1, polarity, connector mating and enclosure clearance against supplier drawings and physical parts. Use the controlled CAD and manufacturing files for fabrication, assembly and release decisions. This viewer copy is for visual inspection only.

- Source board in this revision is `cad/GR86_Rev1.kicad_pcb` under `rev2/ASC-R2D-BASE-3`.
- Source PCB SHA-256 `0d8e5f676846cfb9301099ec459a6f382ae98212f143487818d11fd61c585e8d`
- Preview PCB SHA-256 `9612a71ce927d78fce56e7455f0d03e8e58cb9a4eb04c69fec29d3232cbbd408`
- The only PCB edits replace footprint model entries. Removing those entries yields byte-identical board content. The archive uses 64 unique STEP files deduplicated by SHA-256. References are relative to `${KIPRJMOD}/models/` and require no installed 3D library.
- The archive includes **SHA256SUMS** for the preview board, reference map, documentation and models.
