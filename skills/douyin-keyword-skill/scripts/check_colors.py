"""Check score boundaries, persisted colors, and conditional formatting."""
from pathlib import Path
from tempfile import TemporaryDirectory
from openpyxl import Workbook, load_workbook
from build_workbook import add_sheet, apply_score_colors

def main():
    wb = Workbook(); wb.remove(wb.active)
    scores = list(range(1, 11)) + [None, 0, 11, '7', True]
    ws = add_sheet(wb, 'scores', ['word', 'score'], [[str(i), n] for i, n in enumerate(scores)])
    apply_score_colors(ws, [2])
    empty = add_sheet(wb, 'empty', ['score'], [])
    apply_score_colors(empty, [1])
    with TemporaryDirectory() as folder:
        path = Path(folder) / 'colors.xlsx'; wb.save(path)
        saved = load_workbook(path)
        ws = saved['scores']
        assert [ws.cell(i+2, 2).value for i in range(len(scores))] == scores
        for i, score in enumerate(scores, 2):
            expected = 'FFC7CE' if type(score) is int and 1 <= score <= 3 else 'FFEB9C' if type(score) is int and 4 <= score <= 6 else 'C6EFCE' if type(score) is int and 7 <= score <= 10 else None
            assert ws.cell(i, 2).fill.fgColor.rgb[-6:] == expected if expected else ws.cell(i, 2).fill.patternType is None
        assert len(ws.conditional_formatting) == 1
        assert len(next(iter(ws.conditional_formatting._cf_rules.values()))) == 3
        assert ws['B1'].fill.fgColor.rgb[-6:] == '123B5D'
        assert len(saved['empty'].conditional_formatting) == 0
    print('通过评分颜色、边界、保存后条件格式和数值不变检查')

if __name__ == '__main__': main()
