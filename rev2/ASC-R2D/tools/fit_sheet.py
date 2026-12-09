"""Create a US Letter, 1:1 top-view fit drawing with the project's KiCad Python."""
import argparse
import hashlib
import math
from pathlib import Path

import pcbnew as pcb


def write_sheet(board_file, out):
    board = pcb.LoadBoard(str(board_file))
    scale = 72 / 25.4
    def screen(x, y):
        return 99 + (x + 22.8) * scale, 640 - (y + 10) * scale

    stream = []
    def text(x, y, caption, size=9):
        caption = caption.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
        stream.append(f'0 g BT /F1 {size:g} Tf {x:.3f} {y:.3f} Td ({caption}) Tj ET')

    def path(points, close=False):
        for i, (x, y) in enumerate(points):
            px, py = screen(x, y)
            stream.append(f'{px:.4f} {py:.4f} {"l" if i else "m"}')
        stream.append('h S' if close else 'S')

    outline = pcb.SHAPE_POLY_SET()
    if not board.GetBoardPolygonOutlines(outline) or outline.OutlineCount() != 1:
        raise ValueError('Expected a single board outline')
    loop = outline.COutline(0)
    stream.append('0 G 0.7 w')
    path([tuple(v/1e6 for v in loop.CPoint(i)) for i in range(loop.PointCount())], True)
    text(60, 738, 'GR86 Rev2 ASC-R2D  /  Enclosure fit', 19)
    text(60, 715, 'Top view. Print on US Letter at 100% or Actual Size. Measure the scale bar first.')
    text(60, 700, 'Solid line is Edge.Cuts. Dashed boxes are projected component courtyards.')
    text(60, 685, 'Assembled plugs, cable exits, component height and mounting hardware need a physical fit check.')
    labels = {'F1': 'MAIN', 'J706': 'FLEX', 'J705': 'DISPLAY', 'J701': 'A1',
              'J702': 'A2', 'J703': 'A3', 'J704': 'A4', 'J1201': 'USB', 'J801': 'SD',
              'Q1103': 'Q1103'}
    for ref, label in labels.items():
        fp = board.FindFootprintByReference(ref)
        courtyard = fp.GetCourtyard(fp.GetLayer())
        if not courtyard.OutlineCount():
            raise ValueError(f'Missing native courtyard on {ref}')
        rect = courtyard.BBox()
        left, top = (v / 1e6 for v in rect.GetOrigin())
        right, bottom = (v / 1e6 for v in rect.GetEnd())
        stream.append('0.45 G 0.45 w [2 2] 0 d')
        path([(left, top), (right, top), (right, bottom), (left, bottom)], True)
        x, y = screen((left+right)/2, (top+bottom)/2)
        text(x - 1.7*len(label), y - 2, label, 6.5)
    stream.append('0 G 0.6 w [] 0 d')
    for ref in ('MH901', 'MH902', 'MH903', 'MH904', 'MH1401', 'MH1402'):
        pad, = board.FindFootprintByReference(ref).Pads()
        cx, cy = (v/1e6 for v in pad.GetPosition())
        rad = pad.GetDrillSize().x / 2e6
        path([(cx+rad*math.cos(i*math.pi/48), cy+rad*math.sin(i*math.pi/48)) for i in range(96)], True)
    text(60, 307, 'PCB outline envelope    120.8 x 99.0 mm', 12)
    text(60, 285, 'Mounting holes are plotted at the six native drill centers. All six are nominal 4.4 mm NPTH.')
    text(60, 265, 'Check the left extension with MAIN and FLEX mated and latched. Check USB and card withdrawal.')
    text(60, 244, 'Q1103 is on the rear face. Include its body, insulation clearance and shell standoffs.')
    x = 60
    stream.append(f'{x} 186 m {x+50*scale:.6f} 186 l S {x} 181 m {x} 191 l S '
                  f'{x+50*scale:.6f} 181 m {x+50*scale:.6f} 191 l S')
    text(60, 165, '50.00 mm scale check')
    text(60, 89, 'Board SHA-256  ' + hashlib.sha256(board_file.read_bytes()).hexdigest(), 7)
    text(60, 72, 'Engineering fit drawing. Match the board revision and verify scale before use.', 8)
    content = ('\n'.join(stream)+'\n').encode('ascii')
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Count 1 /Kids [3 0 R] >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
               b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
               f'<< /Length {len(content)} >>\nstream\n'.encode()+content+b'endstream']
    data = bytearray(b'%PDF-1.4\n')
    offsets = [0]
    for i, obj in enumerate(objects, 1):
        offsets.append(len(data)); data.extend(f'{i} 0 obj\n'.encode()+obj+b'\nendobj\n')
    position = len(data)
    data.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:
        data.extend(f'{offset:010d} 00000 n \n'.encode())
    data.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{position}\n%%EOF\n'.encode())
    out.write_bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    write_sheet(args.board, args.output)
