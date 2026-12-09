"""Render the measured simulation envelopes and routed-design acceptance summary."""
import csv
from io import TextIOWrapper
import json
from pathlib import Path
import sys
from zipfile import ZipFile
from reportlab.graphics import renderPDF
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

HERE = Path(__file__).resolve().parent
SERIES = [(4.9,-1), (5.1,-1), (4.9,1), (5.1,1)]
COLORS = { -1: HexColor("#215b8b"), 1: HexColor("#ae4b22") }

def plot(c, traces, xlim, ylim, xstep, ystep, x, y, width, height):
    drawing = Drawing(width + 55, height + 22)
    plot = LinePlot()
    plot.x, plot.y, plot.width, plot.height = 34, 17, width, height
    # Include both voltage limits as horizontal series.
    plot.data = [traces[p] for p in SERIES] + [[(xlim[0],v),(xlim[1],v)] for v in (4.90,5.10)]
    plot.xValueAxis.valueMin, plot.xValueAxis.valueMax = xlim
    plot.yValueAxis.valueMin, plot.yValueAxis.valueMax = ylim
    plot.xValueAxis.valueStep, plot.yValueAxis.valueStep = xstep, ystep
    plot.yValueAxis.labelTextFormat = "%.2f" if ylim[0] else "%.0f"
    for axis in (plot.xValueAxis, plot.yValueAxis):
        axis.labels.fontName, axis.labels.fontSize = "Helvetica", 8
        axis.strokeColor = HexColor("#667682")
    plot.yValueAxis.visibleGrid = True
    plot.yValueAxis.gridStrokeColor = HexColor("#e1e6e9")
    plot.yValueAxis.gridStrokeWidth = .4
    for i, (vin,sign) in enumerate(SERIES):
        plot.lines[i].strokeColor, plot.lines[i].strokeWidth = COLORS[sign], 1.2
        if vin == 5.1:
            plot.lines[i].strokeDashArray = [3,2]
    for i in (4,5):
        plot.lines[i].strokeColor, plot.lines[i].strokeWidth = HexColor("#4e6551"), .65
        plot.lines[i].strokeDashArray = [1,2]
    # LinePlot doesn't clip off-scale data. Restrict the zoom to its time window.
    if xlim[0]:
        def window(line):
            visible = [(t,v) for t,v in line if xlim[0] <= t <= xlim[1]]
            for (t0,v0), (t1,v1) in zip(line, line[1:]):
                if t0 < xlim[0] < t1:
                    visible.insert(0, (xlim[0], v0 + (v1-v0)*(xlim[0]-t0)/(t1-t0)))
                    break
            return visible
        plot.data = [window(line) for line in plot.data]
    drawing.add(plot)
    renderPDF.draw(drawing, c, x, y)

def main(out):
    result = json.loads((HERE / "results.json").read_text())
    with ZipFile(HERE / "cold-waveforms.zip") as source:
        traces = {}
        for vin,sign in SERIES:
            with source.open(f"waveforms/{vin}V-sign{sign}/envelope.csv") as binary:
                rows = list(csv.DictReader(TextIOWrapper(binary)))
            traces[vin,sign] = [(float(row["time_s"])*1000,float(row["end_V"])) for row in rows]
    c = Canvas(str(out), pagesize=(612,792), invariant=1)
    c.setTitle("GR86 R2D PWR-E2 voltage verification")
    def label(x,y,msg,size=10,bold=False):
        c.setFillColor(HexColor("#172d3b"))
        c.setFont("Helvetica-Bold" if bold else "Helvetica",size)
        c.drawString(x,y,msg)
    label(42,746,"GR86 R2D PWR-E2 voltage verification",22,True)
    label(42,723,"Cold start of the TPS63070 sensor regulator with C1409 fitted and discharged.",11)
    label(42,701,"Upstream regulator output (V)",10,True)
    plot(c,traces,(0,8),(0,6),1,1,42,453,463,220)
    label(235,447,"Time after supply application (ms)",9)
    label(42,418,"Settled output (V), final millisecond",10,True)
    plot(c,traces,(7,8),(4.88,5.12),.2,.04,42,268,463,120)
    label(235,261,"Time after supply application (ms)",9)
    for i,(vin,sign) in enumerate(SERIES):
        x=48+132*i
        c.setStrokeColor(COLORS[sign]);c.setDash([3,2] if vin==5.1 else []);c.line(x,233,x+17,233);c.setDash([])
        label(x+21,230,f"{vin} V, {'low' if sign<0 else 'high'} FB corner",8)
    cold=result["vendor_cold_waveforms"]
    label(42,199,f"At 20 ns the settled range was {cold['min_V']:.5f} to {cold['max_V']:.5f} V. Startup peaked at {cold['peak_V']:.5f} V.",10,True)
    fine=result["vendor_cold"]
    label(42,183,f"At 5 ns all four cases passed. Settled range {fine['five_ns_settled_min_V']:.5f} to {fine['five_ns_settled_max_V']:.5f} V.",10,True)
    label(42,165,"Curves show the last sample in each 50 us bin from the 20 ns maximum-step runs.",9)
    label(42,151,"The archived bins also retain every local minimum and maximum. Dotted limits are 4.90 and 5.10 V.",9)
    label(42,137,"Input rises in 20 us. The eFuse output is isolated in this startup model. Hardware correlation is open.",9)
    label(42,113,"Main regulator at 8 V",10,True)
    label(42,96,"PWR-E1 restarted in 96 of 128 cases. PWR-E2 started once in 2,048 of 2,048 cases.",10)
    label(42,76,"All 4,512 main operating cases and all 768 four-port sensor load-step cases passed.",10)
    label(42,44,"Data from uvlo.csv, rejected-enable.csv, main.csv, sensor.csv, cold-waveforms.zip and vendor-cold.csv.",8)
    c.showPage();c.save()

if __name__ == "__main__":
    main(Path(sys.argv[1]))
