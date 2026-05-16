"""
下载地图瓦片供离线使用
用法: python download_tiles.py [--zoom-min 7] [--zoom-max 14] [--output ./tiles]
"""
import os
import argparse
import math
import urllib.request
import time
import sys


BBOX = {
    'min_lat': 35.6,
    'max_lat': 37.4,
    'min_lon': 111.7,
    'max_lon': 113.9
}

TILE_URL_TEMPLATE = 'https://webrd0{s}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}'
SUBDOMAINS = ['1', '2', '3', '4']

RETRY_COUNT = 3
RETRY_DELAY = 1.0
REQUEST_TIMEOUT = 15


def lat_lon_to_tile(lat, lon, zoom):
    n = 2 ** zoom
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.log(math.tan(math.radians(lat)) + 1.0 / math.cos(math.radians(lat))) / math.pi) / 2.0 * n)
    x = max(0, min(x, n - 1))
    y = max(0, min(y, n - 1))
    return x, y


def download_tile(url, save_path, subdomain_idx=0):
    s = SUBDOMAINS[subdomain_idx % len(SUBDOMAINS)]
    full_url = url.format(s=s)

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Referer': 'https://www.amap.com/'
    }

    req = urllib.request.Request(full_url, headers=headers)

    for attempt in range(RETRY_COUNT):
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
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
                print(f'  FAILED: {full_url} -> {e}')
                return False
    return False


def main():
    parser = argparse.ArgumentParser(description='下载地图瓦片供离线使用')
    parser.add_argument('--zoom-min', type=int, default=7, help='最小缩放级别 (默认: 7)')
    parser.add_argument('--zoom-max', type=int, default=14, help='最大缩放级别 (默认: 14)')
    parser.add_argument('--output', type=str, default='./tiles', help='输出目录 (默认: ./tiles)')
    args = parser.parse_args()

    output_dir = os.path.abspath(args.output)
    print(f'瓦片下载工具')
    print(f'区域: lat [{BBOX["min_lat"]}, {BBOX["max_lat"]}], lon [{BBOX["min_lon"]}, {BBOX["max_lon"]}]')
    print(f'缩放级别: {args.zoom_min} - {args.zoom_max}')
    print(f'输出目录: {output_dir}')
    print()

    total_tiles = 0
    downloaded = 0
    failed = 0
    skipped = 0

    for zoom in range(args.zoom_min, args.zoom_max + 1):
        x_min, y_min = lat_lon_to_tile(BBOX['max_lat'], BBOX['min_lon'], zoom)
        x_max, y_max = lat_lon_to_tile(BBOX['min_lat'], BBOX['max_lon'], zoom)

        tiles_in_zoom = (x_max - x_min + 1) * (y_max - y_min + 1)
        total_tiles += tiles_in_zoom
        print(f'Zoom {zoom}: x=[{x_min},{x_max}] y=[{y_min},{y_max}] 共 {tiles_in_zoom} 张瓦片')

    print(f'\n总计需要下载: {total_tiles} 张瓦片')
    print('开始下载...\n')

    for zoom in range(args.zoom_min, args.zoom_max + 1):
        x_min, y_min = lat_lon_to_tile(BBOX['max_lat'], BBOX['min_lon'], zoom)
        x_max, y_max = lat_lon_to_tile(BBOX['min_lat'], BBOX['max_lon'], zoom)

        zoom_downloaded = 0
        zoom_failed = 0
        zoom_skipped = 0

        for x in range(x_min, x_max + 1):
            for y in range(y_min, y_max + 1):
                save_path = os.path.join(output_dir, str(zoom), str(x), f'{y}.png')

                if os.path.exists(save_path) and os.path.getsize(save_path) > 100:
                    zoom_skipped += 1
                    skipped += 1
                    continue

                url = TILE_URL_TEMPLATE
                ok = download_tile(url, save_path, x)
                if ok:
                    zoom_downloaded += 1
                    downloaded += 1
                else:
                    zoom_failed += 1
                    failed += 1

                time.sleep(0.05)

        print(f'  Zoom {zoom}: 下载 {zoom_downloaded}, 跳过 {zoom_skipped}, 失败 {zoom_failed}')

    print(f'\n下载完成!')
    print(f'  成功下载: {downloaded}')
    print(f'  已存在跳过: {skipped}')
    print(f'  失败: {failed}')
    print(f'  总计: {total_tiles}')

    if failed > 0:
        print(f'\n有 {failed} 张瓦片下载失败，可以重新运行此脚本进行断点续传。')

    print(f'\n瓦片保存在: {output_dir}')
    print('服务端已配置自动从本地 tiles 目录加载瓦片，无需额外操作。')


if __name__ == '__main__':
    main()
