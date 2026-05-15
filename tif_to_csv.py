import rasterio
import numpy as np
import pandas as pd
import os

def tif_to_csv(tif_path):
    print(f"Processing {tif_path}...")
    try:
        with rasterio.open(tif_path) as src:
            print(f"File info: {src.meta}")
            
            # Read the first band (assuming single band for wind speed)
            # If multiple bands, we might need to adjust
            data = src.read(1)
            
            # Create meshgrid of coordinates
            rows, cols = np.indices(data.shape)
            xs, ys = rasterio.transform.xy(src.transform, rows, cols, offset='center')
            
            # Flatten arrays
            # xs and ys are lists of lists (or 2D arrays depending on how they are generated, 
            # actually rasterio.transform.xy returns tuple of lists if passed 2d arrays)
            # But let's verify. rasterio.transform.xy with 2D input returns 2D output? 
            # No, it returns list of list usually or 1D if flattened.
            # To be safe and efficient with memory:
            
            # Better approach for large files: iterate or use flattening
            # But for standard use let's try flattening
            
            # Get transform
            transform = src.transform
            
            # Generate coordinate arrays
            # We can use the transform to calculate x, y for each pixel
            # x = col * transform.a + row * transform.b + transform.c
            # y = col * transform.d + row * transform.e + transform.f
            
            cols_grid, rows_grid = np.meshgrid(np.arange(src.width), np.arange(src.height))
            
            lons = cols_grid * transform.a + rows_grid * transform.b + transform.c
            lats = cols_grid * transform.d + rows_grid * transform.e + transform.f
            
            # Flatten everything
            flat_lons = lons.flatten()
            flat_lats = lats.flatten()
            flat_data = data.flatten()
            
            # Create DataFrame
            df = pd.DataFrame({
                'longitude': flat_lons,
                'latitude': flat_lats,
                'value': flat_data
            })
            
            # Optional: Remove NoData values
            if src.nodata is not None:
                print(f"Removing NoData values ({src.nodata})...")
                df = df[df['value'] != src.nodata]
            
            output_file = os.path.splitext(tif_path)[0] + ".csv"
            print(f"Saving to {output_file}...")
            df.to_csv(output_file, index=False)
            print("Done!")
            print(f"Preview:\n{df.head()}")

    except Exception as e:
        print(f"Error processing {tif_path}: {e}")

if __name__ == "__main__":
    target_file = "edited__1__wind-speed_100m (1).tif"
    if os.path.exists(target_file):
        tif_to_csv(target_file)
    else:
        print(f"File not found: {target_file}")
