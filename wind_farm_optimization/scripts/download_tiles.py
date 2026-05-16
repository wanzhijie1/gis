"""
下载地图瓦片供离线使用
用法: python download_tiles.py [--zoom-min 7] [--zoom-max 14] [--output ./tiles]
"""
import os
import argparse
import math
import urllib.request
import ssl
import time
import json
from concurrent.futures import ThreadPoolExecutor, as_completed


BBOX = {
    'min_lat': 35.6,
    'max_lat': 37.4,
    'min_lon': 111.7,
    'max_lon': 113.9
}

TILE_URL_TEMPLATE = 'https://webrd0{s}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}'
SUBDOMAINS = ['1', '2', '3', '4']

RETRY_COUNT = 3
RETRY_DELAY = 0.5
REQUEST_TIMEOUT = 20
MAX_WORKERS = 8

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': 'https://www.amap.com/',
    'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8'
}


def lat_lon_to_tile(lat, lon, zoom):
    n = 2 ** zoom
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.log(math.tan(math.radians(lat)) + 1.0 / math.cos(math.radians(lat))) / math.pi) / 2.0 * n)
    x = max(0, min(x, n - 1))
    y = max(0, min(y, n - 1))
    return x, y


def download_tile(zoom, x, y, save_path):
    s = SUBDOMAINS[(x + y) % len(SUBDOMAINS)]
    full_url = TILE_URL_TEMPLATE.replace('{s}', s).replace('{x}', str(x)).replace('{y}', str(y)).replace('{z}', str(zoom))

    req = urllib.request.Request(full_url, headers=HEADERS)

    for attempt in range(RETRY_COUNT):
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT, context=SSL_CTX) as resp:
                data = resp.read()
                if len(data) < 100:
                    raise ValueError(f'Tile data too small ({len(data)} bytes)')
                os.makedirs(os.path.dirname(save_path), exist_ok=True)
                with open(save_path, 'wb') as f:
                    f.write(data)
                return True
        except Exception as e:
            if attempt < RETRY_COUNT - 1:
                time.sleep(RETRY_DELAY * (attempt + 1))
            else:
                return False
    return False


def download_task(args):
    zoom, x, y, save_path = args
    if os.path.exists(save_path) and os.path.getsize(save_path) > 100:
        return 'skip'
    ok = download_tile(zoom, x, y, save_path)
    return 'ok' if ok else 'fail'


def main():
    parser = argparse.ArgumentParser(description='下载地图瓦片供离线使用')
    parser.add_argument('--zoom-min', type=int, default=7, help='最小缩放级别 (默认: 7)')
    parser.add_argument('--zoom-max', type=int, default=14, help='最大缩放级别 (默认: 14)')
    parser.add_argument('--output', type=str, default='./tiles', help='输出目录 (默认: ./tiles)')
    parser.add_argument('--workers', type=int, default=8, help='并发下载线程数 (默认: 8)')
    args = parser.parse_args()

    output_dir = os.path.abspath(args.output)
    workers = max(1, min(args.workers, 20))

    print('瓦片下载工具')
    print(f'区域: lat [{BBOX["min_lat"]}, {BBOX["max_lat"]}], lon [{BBOX["min_lon"]}, {BBOX["max_lon"]}]')
    print(f'缩放级别: {args.zoom_min} - {args.zoom_max}')
    print(f'输出目录: {output_dir}')
    print(f'并发线程: {workers}')
    print()

    all_tasks = []
    for zoom in range(args.zoom_min, args.zoom_max + 1):
        x_min, y_min = lat_lon_to_tile(BBOX['max_lat'], BBOX['min_lon'], zoom)
        x_max, y_max = lat_lon_to_tile(BBOX['min_lat'], BBOX['max_lon'], zoom)
        tiles_in_zoom = (x_max - x_min + 1) * (y_max - y_min + 1)
        print(f'Zoom {zoom}: x=[{x_min},{x_max}] y=[{y_min},{y_max}] 共 {tiles_in_zoom} 张瓦片')
        for x in range(x_min, x_max + 1):
            for y in range(y_min, y_max + 1):
                save_path = os.path.join(output_dir, str(zoom), str(x), f'{y}.png')
                all_tasks.append((zoom, x, y, save_path))

    total = len(all_tasks)
    print(f'\n总计: {total} 张瓦片')
    print('开始下载...\n')

    downloaded = 0
    skipped = 0
    failed = 0
    last_print = time.time()

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(download_task, task): task for task in all_tasks}
        for future in as_completed(futures):
            result = future.result()
            if result == 'ok':
                downloaded += 1
            elif result == 'skip':
                skipped += 1
            else:
                failed += 1

            now = time.time()
            if now - last_print >= 5.0:
                done = downloaded + skipped + failed
                pct = done / total * 100 if total else 0
                print(f'  进度: {done}/{total} ({pct:.1f}%) 下载:{downloaded} 跳过:{skipped} 失败:{failed}')
                last_print = now

    print(f'\n下载完成!')
    print(f'  成功下载: {downloaded}')
    print(f'  已存在跳过: {skipped}')
    print(f'  失败: {failed}')
    print(f'  总计: {total}')

    if failed > 0:
        print(f'\n有 {failed} 张瓦片下载失败，可以重新运行此脚本进行断点续传。')

    print(f'\n瓦片保存在: {output_dir}')
    print('服务端已配置自动从本地 tiles 目录加载瓦片，无需额外操作。')


if __name__ == '__main__':
    main()
