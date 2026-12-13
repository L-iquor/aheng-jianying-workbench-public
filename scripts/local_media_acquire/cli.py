from __future__ import annotations
import argparse
import hashlib
import html
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen
URL_RE = re.compile('REDACTED_11755')
DOUYIN_VIDEO_RE = re.compile('REDACTED_11756')
USER_AGENT = 'REDACTED_11757'

class AcquireError(RuntimeError):
    pass

def _slug(value: str, limit: int=80) -> str:
    value = re.sub('REDACTED_11758', '_', value).strip('REDACTED_11759')
    value = re.sub('REDACTED_111', '_', value)
    return (value[:limit] or 'media').rstrip('REDACTED_11759')

def _canonical_video_url(value: str) -> str:
    match = re.search('REDACTED_11760', value)
    return f'REDACTED_11761{match.group(1)}' if match else value

def _extract_urls(text: str) -> list[str]:
    return list(dict.fromkeys((_canonical_video_url(value.rstrip('REDACTED_11762')) for value in URL_RE.findall(text))))

def _chrome_path(browser: str) -> Path:
    candidates = {'chrome': [Path('REDACTED_11763'), Path('REDACTED_11764')], 'edge': [Path('REDACTED_11765'), Path('REDACTED_11766')]}
    for candidate in candidates[browser]:
        if candidate.is_file():
            return candidate
    raise AcquireError(f'REDACTED_11767{browser}REDACTED_11768')

def _web_search_douyin(query: str, limit: int) -> list[str]:
    request = Request('REDACTED_11769' + quote(f'REDACTED_11770{query}'), headers={'REDACTED_11771': USER_AGENT})
    try:
        with urlopen(request, timeout=15) as response:
            body = response.read().decode('utf-8', 'ignore')
    except Exception:
        return []
    decoded = html.unescape(body).replace('REDACTED_11772', '/').replace('\\/', '/')
    return list(dict.fromkeys((_canonical_video_url(url) for url in DOUYIN_VIDEO_RE.findall(decoded))))[:limit]

def _web_search_douyin_targets(query: str, limit: int) -> list[str]:
    import requests
    targets: list[str] = []
    for base in ('REDACTED_11773', 'REDACTED_11774'):
        try:
            body = requests.get(base + quote(query + 'REDACTED_11775'), headers={'REDACTED_11771': USER_AGENT}, timeout=20).text
        except Exception:
            continue
        decoded = html.unescape(body).replace('\\/', '/')
        targets.extend(re.findall('REDACTED_11776', decoded, re.I))
    return list(dict.fromkeys(targets))[:limit]

def _playwright_context(browser: str, headed: bool):
    from playwright.sync_api import sync_playwright
    runtime = sync_playwright().start()
    profile = Path(os.environ.get('LOCALAPPDATA', tempfile.gettempdir())) / 'REDACTED_11777' / browser
    profile.mkdir(parents=True, exist_ok=True)
    context = runtime.chromium.launch_persistent_context(str(profile), executable_path=str(_chrome_path(browser)), headless=not headed, viewport={'width': 1280, 'height': 900}, user_agent=USER_AGENT, args=['REDACTED_11778', 'REDACTED_11779'])
    return (runtime, context)

def _browser_search_douyin(query: str, limit: int, browser: str, headed: bool) -> list[str]:
    runtime, context = _playwright_context(browser, headed)
    try:
        page = context.new_page()
        result_ids: list[str] = []

        def collect_ids(value: Any) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    if key in {'aweme_id', 'group_id'} and re.fullmatch('REDACTED_11780', str(item or '')):
                        result_ids.append(str(item))
                    else:
                        collect_ids(item)
            elif isinstance(value, list):
                for item in value:
                    collect_ids(item)

        def record_search(response) -> None:
            if 'search' not in response.url or 'douyin.com' not in response.url:
                return
            content_type = response.headers.get('REDACTED_11781', '').lower()
            if 'json' not in content_type:
                return
            try:
                collect_ids(response.json())
            except Exception:
                pass
        page.on('response', record_search)
        page.goto('REDACTED_11782' + quote(query) + 'REDACTED_11783', wait_until='domcontentloaded', timeout=45000)
        page.wait_for_timeout(5000)
        urls = page.locator('REDACTED_11784').evaluate_all('REDACTED_11785')
        urls.extend((f'REDACTED_11761{value}' for value in result_ids))
        return list(dict.fromkeys((_canonical_video_url(str(url)) for url in urls)))[:limit]
    finally:
        context.close()
        runtime.stop()

def _browser_crawl_douyin_targets(targets: list[str], limit: int, browser: str, headed: bool) -> list[str]:
    if not targets:
        return []
    runtime, context = _playwright_context(browser, headed)
    found: list[str] = []
    try:
        page = context.new_page()
        for target in targets[:3]:
            try:
                page.goto(target, wait_until='domcontentloaded', timeout=30000)
                page.wait_for_timeout(4000)
                urls = page.locator('REDACTED_11784').evaluate_all('REDACTED_11785')
                found.extend((_canonical_video_url(str(url)) for url in urls))
                if len(set(found)) >= limit:
                    break
            except Exception:
                continue
        return list(dict.fromkeys(found))[:limit]
    finally:
        context.close()
        runtime.stop()

def search_douyin(query: str, limit: int, browser: str, headed: bool) -> list[str]:
    urls = _web_search_douyin(query, limit)
    if len(urls) >= limit:
        return urls[:limit]
    targets = _web_search_douyin_targets(query, max(6, limit))
    try:
        browser_urls = _browser_search_douyin(query, limit, browser, headed)
    except Exception:
        browser_urls = []
    combined = list(dict.fromkeys([*urls, *browser_urls]))
    if len(combined) < limit:
        try:
            combined.extend(_browser_crawl_douyin_targets(targets, limit, browser, headed))
        except Exception:
            pass
    return list(dict.fromkeys(combined))[:limit]

def _yt_dlp_download(url: str, directory: Path, cookies_browser: str | None) -> tuple[Path, dict[str, Any]]:
    try:
        import yt_dlp
    except ImportError as exc:
        raise AcquireError('REDACTED_11786') from exc
    template = str(directory / 'REDACTED_11787')
    options: dict[str, Any] = {'outtmpl': template, 'format': 'REDACTED_11788', 'merge_output_format': 'mp4', 'noplaylist': True, 'quiet': True, 'no_warnings': True, 'http_headers': {'REDACTED_11771': USER_AGENT, 'Referer': url}}
    if cookies_browser:
        options['REDACTED_11789'] = (cookies_browser,)
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)
            requested = Path(ydl.prepare_filename(info))
    except Exception as exc:
        raise AcquireError(f'REDACTED_11790{exc}') from exc
    candidates = [requested, requested.with_suffix('REDACTED_1051'), *directory.glob(str(info.get('id', '')) + '.*')]
    output = next((path for path in candidates if path.is_file() and path.stat().st_size > 0), None)
    if output is None:
        raise AcquireError('REDACTED_11791')
    return (output, {'id': info.get('id'), 'title': info.get('title'), 'extractor': info.get('extractor')})

def _browser_capture_download(url: str, directory: Path, browser: str, headed: bool) -> tuple[Path, dict[str, Any]]:
    import requests
    runtime, context = _playwright_context(browser, headed)
    candidates: list[dict[str, Any]] = []
    try:
        page = context.new_page()

        def record(response):
            content_type = response.headers.get('REDACTED_11781', '').lower()
            response_url = response.url
            if content_type.startswith('REDACTED_11792') or 'REDACTED_1051' in response_url.lower() or 'REDACTED_11793' in response_url.lower():
                candidates.append({'url': response_url, 'content_type': content_type, 'status': response.status, 'length': int(response.headers.get('REDACTED_11794', '0') or 0)})
        page.on('response', record)
        page.goto(url, wait_until='domcontentloaded', timeout=45000)
        page.wait_for_timeout(8000)
        try:
            page.locator('video').first.evaluate('REDACTED_11795')
            page.wait_for_timeout(5000)
        except Exception:
            pass
        title = page.title()
        unique = {row['url']: row for row in candidates if row['status'] in {200, 206}}
        ordered = sorted(unique.values(), key=lambda row: ('REDACTED_11793' in row['url'].lower(), -row['length']))[:3]
        deadline = time.monotonic() + 45
        cookies = {row['name']: row['value'] for row in context.cookies()}
        for index, row in enumerate(ordered):
            if time.monotonic() >= deadline:
                break
            if 'REDACTED_11793' in row['url'].lower():
                continue
            output = directory / f'REDACTED_11796{index:02d}REDACTED_1051'
            try:
                with requests.get(row['url'], headers={'Referer': page.url, 'REDACTED_11771': USER_AGENT, 'Range': 'REDACTED_11797'}, cookies=cookies, stream=True, timeout=(8, 15)) as response:
                    response.raise_for_status()
                    with output.open('wb') as handle:
                        for chunk in response.iter_content(1024 * 1024):
                            if chunk:
                                handle.write(chunk)
            except Exception:
                output.unlink(missing_ok=True)
                continue
            if output.is_file() and output.stat().st_size > 256000:
                return (output, {'title': title, 'media_url': row['url'], 'capture': 'REDACTED_11798'})
            output.unlink(missing_ok=True)
        raise AcquireError('REDACTED_11799')
    finally:
        context.close()
        runtime.stop()

def _probe(path: Path) -> dict[str, Any]:
    command = ['ffprobe', 'REDACTED_998', 'error', 'REDACTED_1002', 'REDACTED_11800', 'REDACTED_1004', 'json', str(path)]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True, encoding='utf-8')
        probe = json.loads(result.stdout)
    except Exception as exc:
        raise AcquireError(f'REDACTED_11801{exc}') from exc
    if not any((stream.get('codec_type') == 'video' for stream in probe.get('streams', []))):
        raise AcquireError('REDACTED_11802')
    duration = float(probe.get('format', {}).get('duration') or 0)
    if duration <= 0:
        raise AcquireError('REDACTED_11803')
    return probe

def _finalize(temp_path: Path, output: Path, source_url: str, metadata: dict[str, Any], method: str) -> dict[str, Any]:
    digest = hashlib.sha256(temp_path.read_bytes()).hexdigest()
    source_id = re.search('REDACTED_11804', source_url)
    stem = _slug(str(metadata.get('title') or (source_id.group(1) if source_id else digest[:16])))
    suffix = temp_path.suffix.lower() if temp_path.suffix else 'REDACTED_1051'
    target = output / f'{stem}-{digest[:12]}{suffix}'
    if not target.exists():
        shutil.move(str(temp_path), target)
    probe = _probe(target)
    manifest = {'schema_version': 1, 'source_url': source_url, 'acquired_at_unix': int(time.time()), 'method': method, 'sha256': digest, 'path': str(target.resolve()), 'bytes': target.stat().st_size, 'probe': probe, 'metadata': metadata, 'policy': 'REDACTED_11805'}
    manifest_path = target.with_suffix(target.suffix + '.media.json')
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    manifest['manifest_path'] = str(manifest_path.resolve())
    return manifest

def acquire_url(url: str, output: Path, *, browser: str, headed: bool, cookies_browser: str | None) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    errors = []
    with tempfile.TemporaryDirectory(prefix='REDACTED_11806') as temporary:
        directory = Path(temporary)
        try:
            path, metadata = _yt_dlp_download(url, directory, cookies_browser)
            return _finalize(path, output, url, metadata, 'REDACTED_11807')
        except Exception as exc:
            errors.append(str(exc))
        try:
            path, metadata = _browser_capture_download(url, directory, browser, headed)
            return _finalize(path, output, url, metadata, 'REDACTED_11808')
        except Exception as exc:
            errors.append(str(exc))
    raise AcquireError('REDACTED_1689'.join(errors))

def acquire(request: str, output: Path, *, limit: int=8, download_count: int=1, browser: str='chrome', headed: bool=False, cookies_browser: str | None=None, search_only: bool=False) -> dict[str, Any]:
    urls = _extract_urls(request)
    mode = 'url' if urls else 'search'
    if not urls:
        urls = search_douyin(request.strip(), limit, browser, headed)
    if search_only:
        return {'ok': bool(urls), 'mode': mode, 'query': request, 'urls': urls}
    if not urls:
        raise AcquireError('REDACTED_11809')
    results, errors = ([], [])
    for url in urls[:download_count]:
        try:
            results.append(acquire_url(url, output, browser=browser, headed=headed, cookies_browser=cookies_browser))
        except Exception as exc:
            errors.append({'url': url, 'error': str(exc)})
    return {'ok': bool(results), 'mode': mode, 'query': request, 'searched_urls': urls, 'downloads': results, 'errors': errors}

def main(argv: list[str] | None=None) -> int:
    parser = argparse.ArgumentParser(description='REDACTED_11810')
    parser.add_argument('request', help='REDACTED_11811')
    parser.add_argument('REDACTED_820', type=Path, default=Path.cwd() / 'REDACTED_11812')
    parser.add_argument('REDACTED_69', type=int, default=8)
    parser.add_argument('REDACTED_11813', type=int, default=1)
    parser.add_argument('REDACTED_11814', choices=('chrome', 'edge'), default='chrome')
    parser.add_argument('REDACTED_11815', action='store_true', help='REDACTED_11816')
    parser.add_argument('REDACTED_11817', choices=('chrome', 'edge'))
    parser.add_argument('REDACTED_11818', action='store_true')
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 50 or not 1 <= args.download_count <= args.limit:
        parser.error('REDACTED_11819')
    try:
        result = acquire(args.request, args.output.expanduser().resolve(), limit=args.limit, download_count=args.download_count, browser=args.browser, headed=args.headed, cookies_browser=args.cookies_from_browser, search_only=args.search_only)
    except Exception as exc:
        result = {'ok': False, 'error': str(exc)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get('ok') else 2
if __name__ == '__main__':
    raise SystemExit(main())
