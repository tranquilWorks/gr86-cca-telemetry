"""Build a blank first-article traveler for the routed power ECO while retaining all issued tests."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
ISSUED = HERE.parents[1] / "ASC-R2D"
CHANGES = {
    "FA01": ("Read the PWR-E2 rear mark. Inspect U122 pin 1, R122/R123/R126, C132 and both can polarities against the placement drawing.", "RFQ/assembly-orientation.pdf"),
    "FA04": ("Probe TP122 against its local return. Capture the actual VIN ramp and 5V_EN on the same timebase.", "power-schematic.pdf"),
    "FA05": ("Record the physical PWR-E2 marking. The station expects board ASC-R2D, profile 5, harness H2. Save the merged-image readback hash.", "../../ASC-R2D/firmware/build-identity.json"),
    "FA06": ("From 16 V, step to 6 V and to zero on the isolated fixture. Measure input, EN and TP122 turn-off and recovery. Record the actual source slew.", "enable-shutdown.csv"),
    "FA09": ("At four connected ports, capture first valid pressure after turn-on, loss of excitation and recovery after restoring it.", "ramp.csv"),
    "FA19": ("Measure the assembled gap above C131 and C507, the standoffs and the fixture. Record minimum rear clearance and check each mated cable corridor.", "drawings/step-solids.json"),
    "FA20": ("Record local temperature at U121, L121 and the rear reservoir cans. Compare to the rated conditions for the actual parts.", "part-review.csv"),
    "FA24": ("Repeat main startup at 8 V and 16 V. Record local VIN, 5V_EN, TP122 and the voltage across U122. Check for one enable, startup overshoot and ripple.", "uvlo.csv"),
    "FA25": ("Inspect U122's shunt land and both rear polymer joints after second reflow. Record polarity and actual retention at each reference.", "RFQ/placement-datums.csv"),
    "FA26": ("Start with all reservoirs discharged and repeat after precharge. Capture U1401 output, both sides of U501 and the worst loaded connector at its own return. Record reconnection and short recovery.", "HUMAN-REVIEW-BEFORE-ORDERING.md"),
    "FA27": ("Measure U501 input current and limit behavior at actual low rail voltage. Record D121, U121, C131 and C507 temperatures with the two loads present.", "ramp.csv"),
    "FA28": ("Record the screen MPN, input rating and inrush. Keep pressure and SD logging active during display-only disturbances. Archive the simultaneous outputs.", "../../ASC-R2D/verification/display-window.json"),
    "FA29": ("Measure the hot mated loop on each finished loom. Bind each raw capture to serial, loom, firmware and condition. Run the signed-off pressure and uncertainty criteria on both acquisition directions.", "fa29.py"),
    "FA30": ("During the vehicle crank capture VIN at U121, 5V_EN and TP122 together. Compare the logger's recorded gaps and recovery to the scoped event.", "uvlo.csv"),
    "FA31": ("Check the PWR-E2 revision legend and the location and probing side of all 40 test pads.", "drawings/service-legend.pdf"),
    "FA32": ("Run the station on the enrolled serial. Qualify it first with one good board and a disconnected fixture lead, and retain both travelers.", "../../ASC-R2D/assembly/serial-itp.md"),
    "FA33": ("Add the 0.15 to 0.99 to 0.15 A main step. Test board excitation from zero to 75 mA and back at each of J701 to J704. Record local returns, remote B minus A and time outside each limit.", "README.md"),
    "FA35": ("Bind the supplier signoff to the final RFQ hashes. Record supplier allocation of F1101/R122/R123, shared mask openings and rear reflow retention for each lot.", "RFQ/README.md"),
}

def main():
    with (ISSUED / "verification/first-article.csv").open(newline="") as source:
        rows = list(csv.DictReader(source))
    expected = {f"FA{i:02}" for i in range(1,36)}
    if {r["test_id"] for r in rows} != expected or len(rows) != 35 or CHANGES.keys() - expected:
        raise ValueError("Issued traveler coverage changed")
    for row in rows:
        if row["disposition"] != "UNTESTED" or any(row[k] for k in ("board_serial","measured_value_and_units","raw_capture_path","operator_date")):
            raise ValueError("Expected a blank qualification template")
        row["candidate_mark"] = "GR86 R2D PWR-E2"
        row["pwr_e2_check"], row["reference_file"] = CHANGES.get(row["test_id"], ("","../../ASC-R2D/assembly/first-article-guide.md"))
        if not (HERE / row["reference_file"]).is_file():
            raise ValueError(row["reference_file"])
    with (HERE / "first-article.csv").open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

if __name__ == "__main__":
    main()
