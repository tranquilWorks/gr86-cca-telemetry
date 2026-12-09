# ASC-R2C assembly review for 25 units

Use the board marking GR86 REV2 ASC-R2C and the matching BOM and CPL. This engineering issue is on hold. Record an individual disposition for each supplier substitution before changing the build.

JLC fits U201 ESP32-S3-WROOM-1-N8R2, both fuses, all nine through-hole headers and every other listed factory placement. Fit the PA1616D manually at U401 after incoming board tests. Use the factory film archive with the twenty U401 paste deposits removed. R301 is the open vehicle TX link. R306 is open on the vehicle termination. Maintain the CAN2 population and verify the selected termination for the actual expansion bus.

Inspect the RNM0015A converter contacts, their shared VIN/VOUT lands, the two L1401 terminals, the U401 dry stencil and both sides of the nine through-hole interfaces. Review all four metal layers, solder-mask webs and via treatment on the actual stack. Use the CPL with the side-specific assembly drawings to confirm rotations, as supplier package origins can differ. Check rear Q1103 and L121 for second-side handling. The service drawings identify probe lands and assembly landmarks.

Retain the JLC material reservation, matched designators/rotations, process settings, solder stencil, electrical test and AOI/X-ray records as applicable. Verify the N8R2 module and all out-of-pool parts on the accepted order. Take the initial board through the first-article sequence before authorizing the rest of a production run.

The DDF0008A footprints at U301 and U1002 use TI's 1.05 × 0.45 mm lands at 0.65 mm pitch. Both mask and copper are nominally 1:1, matching JLC's laser-imaged mask guidance. Check the finished webs and registration on the supplier preview. The top-side RNM power and inertial-sensor copper include 0.15 mm distinct land clearances. A finished mask web and the supplier's 2 oz minimum *pad spacing* are separate checks. Obtain DFM acceptance for those exact copper features and the intentional common-net lands. [TI DDF layout](https://www.ti.com/lit/ds/symlink/tcan3403-q1.pdf) · [JLC process capabilities](https://jlcpcb.com/capabilities/pcb-capabilities/)
