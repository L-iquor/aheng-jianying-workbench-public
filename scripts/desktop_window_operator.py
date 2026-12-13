from __future__ import annotations
import argparse
import ctypes
import json
import time
from pathlib import Path
import uiautomation as auto
from PIL import ImageGrab
try:
    from scripts.content_package_gate import OPERATION_STAGES, guard_archived_dispatch, guard_package, guard_source_download
except ModuleNotFoundError:
    from content_package_gate import OPERATION_STAGES, guard_archived_dispatch, guard_package, guard_source_download

def get_window(name: str):
    matches = [item for item in auto.GetRootControl().GetChildren() if item.Name == name]
    if not matches:
        raise RuntimeError(f'REDACTED_8887{name}')
    window = max(matches, key=lambda item: max(0, item.BoundingRectangle.right - item.BoundingRectangle.left) * max(0, item.BoundingRectangle.bottom - item.BoundingRectangle.top))
    handle = window.NativeWindowHandle
    ctypes.windll.user32.ShowWindow(handle, 3)
    ctypes.windll.user32.SetForegroundWindow(handle)
    window.SetActive()
    time.sleep(0.45)
    return (window, window.BoundingRectangle)

def capture(rect, output: str) -> str:
    target = Path(output).resolve()
    analysis_root = Path(__file__).resolve().parents[1] / 'analysis'
    if target.parent == analysis_root:
        raise RuntimeError('REDACTED_8888')
    target.parent.mkdir(parents=True, exist_ok=True)
    ImageGrab.grab(bbox=(int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)), all_screens=True).save(target)
    return str(target)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('REDACTED_8889', required=True)
    parser.add_argument('REDACTED_8890', choices=('screenshot', 'click', 'double', 'right', 'paste', 'key'), required=True)
    parser.add_argument('REDACTED_4620', help='REDACTED_8891')
    parser.add_argument('REDACTED_4621', choices=sorted((*OPERATION_STAGES, 'source_download')), help='REDACTED_8892')
    parser.add_argument('REDACTED_8893', help='REDACTED_8894')
    parser.add_argument('REDACTED_8895', type=int, default=0)
    parser.add_argument('REDACTED_8896', type=int, default=0)
    parser.add_argument('REDACTED_505', default='')
    parser.add_argument('REDACTED_8897', default='')
    parser.add_argument('REDACTED_8898', action='store_true')
    parser.add_argument('REDACTED_4623', type=float, default=0.8)
    parser.add_argument('REDACTED_8899')
    args = parser.parse_args()
    if args.action != 'screenshot':
        if not args.package or not args.operation:
            parser.error('REDACTED_8900')
        if args.operation == 'source_download':
            if not args.source_root:
                parser.error('REDACTED_8901')
            guard_source_download(args.package, args.source_root)
        elif args.operation == 'dispatch':
            guard_archived_dispatch(args.package)
        else:
            guard_package(args.package, args.operation)
    _, rect = get_window(args.window)
    x = int(rect.left + args.x)
    y = int(rect.top + args.y)
    if args.action == 'click':
        auto.Click(x, y)
    elif args.action == 'double':
        auto.Click(x, y)
        time.sleep(0.08)
        auto.Click(x, y)
    elif args.action == 'right':
        auto.RightClick(x, y)
    elif args.action == 'paste':
        auto.Click(x, y)
        auto.SetClipboardText(args.text)
        auto.SendKeys('REDACTED_8902')
        if args.enter:
            auto.SendKeys('REDACTED_8903')
    elif args.action == 'key':
        auto.SendKeys(args.keys)
    time.sleep(args.wait)
    result = {'ok': True, 'window': args.window, 'REDACTED_8904': [int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)], 'point': [x, y]}
    if args.out:
        result['screenshot'] = capture(rect, args.out)
    print(json.dumps(result, ensure_ascii=False))
if __name__ == '__main__':
    main()
