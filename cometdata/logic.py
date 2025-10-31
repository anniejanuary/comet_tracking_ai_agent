import re
import pandas as pd
from io import StringIO
import numpy as np

# --- 1. Extract Orbital Elements and Non-Gravitational Parameters ---

def analyze_comet_data(horizons_data: str):
    # --- Helper Function to Convert RA (HMS) to Degrees ---
    def ra_to_degrees(ra_hms):
        """Converts Right Ascension (HH MM SS.ff) to Decimal Degrees."""
        # Handle the comma separator that appears in the raw data
        parts = ra_hms.split()
        h = float(parts[0])
        m = float(parts[1])
        s = float(parts[2].replace(',', ''))
        return (h + m / 60 + s / 3600) * 15

    # --- Helper Function to Convert DEC (DMS) to Degrees ---
    def dec_to_degrees(dec_dms):
        """Converts Declination (sDD MN SC.f) to Decimal Degrees."""
        # Find the sign (s), and split the rest
        match = re.match(r'([+\-])?(\d+)\s+(\d+)\s+([\d\.]+)', dec_dms.strip())
        if not match:
            raise ValueError(f"Invalid DEC format: {dec_dms}")

        sign = -1 if match.group(1) == '-' else 1
        d = float(match.group(2))
        m = float(match.group(3))
        s = float(match.group(4))

        # DEC is always positive unless the first digit is a sign, but Horizons puts it first
        # We must treat the sign separately.
        dec_abs = d + m / 60 + s / 3600
        return sign * dec_abs

    # --- 1. Extract Ephemeris Table Data (RA/DEC) ---

    start_tag = "$$SOE"
    end_tag = "$$EOE"

    start_index = horizons_data.find(start_tag) + len(start_tag)
    end_index = horizons_data.find(end_tag)

    # Extract only the CSV data
    csv_data = horizons_data[start_index:end_index].strip()

    # Define column names (matching the requested QUANTITIES and format)
    column_names = [
        'Date__(UT)__HR:MN', 'Col2', 'Col3', 'R.A._(ICRF)', 'DEC__(ICRF)',
        'T-mag', 'N-mag', 'delta', 'deldot', 'S-O-T,/r', 'S-T-O', 'Cnst', ''
    ]

    # Read the CSV data into a DataFrame
    df = pd.read_csv(
        StringIO(csv_data),
        skiprows=0,
        header=None,
        names=column_names,
        index_col=False,
        sep=r'\s*,\s*',  # Use regex separator to handle varying spaces around commas
        engine='python'  # Required for regex separator
    )

    # Clean up the DataFrame to only include Date, RA, and DEC
    df = df.iloc[:, [0, 3, 4]].copy()
    df.columns = ['Date', 'RA_HMS', 'DEC_DMS']

    # Clean up RA and DEC columns: remove leading/trailing spaces and commas
    df['RA_HMS'] = df['RA_HMS'].str.strip()
    df['DEC_DMS'] = df['DEC_DMS'].str.strip().str.replace(',', '', regex=False)

    # --- 2. Convert to Decimal Degrees ---
    # Apply the conversion functions to the RA and DEC columns
    df['RA_DEG'] = df['RA_HMS'].apply(ra_to_degrees)
    df['DEC_DEG'] = df['DEC_DMS'].apply(dec_to_degrees)

    # --- 3. Calculate Angular Motion ---

    # Total time span in days
    total_time_span = (len(df) - 1) * 1.0

    # Calculate net change
    ra_change = df['RA_DEG'].iloc[-1] - df['RA_DEG'].iloc[0]
    dec_change = df['DEC_DEG'].iloc[-1] - df['DEC_DEG'].iloc[0]

    # Calculate the instantaneous angular speed (rate of change)
    # We can approximate the daily rate by looking at the change from one day to the next.
    df['RA_Rate_deg_day'] = df['RA_DEG'].diff().fillna(0)
    df['DEC_Rate_deg_day'] = df['DEC_DEG'].diff().fillna(0)

    # The average daily rate is the net change divided by the total days
    avg_ra_rate = ra_change / total_time_span
    avg_dec_rate = dec_change / total_time_span

    # Calculate the net angular distance (using simple trigonometry on the sphere, small angle approximation)
    # Angular distance in degrees: sqrt( (delta_RA * cos(DEC_avg))^2 + (delta_DEC)^2 )
    avg_dec_rad = np.radians(df['DEC_DEG'].mean())
    net_angular_distance_deg = np.sqrt(
        (ra_change * np.cos(avg_dec_rad)) ** 2 + dec_change ** 2)

    # Calculate the average angular speed
    avg_angular_speed_deg_day = net_angular_distance_deg / total_time_span
    avg_angular_speed_arcsec_hour = avg_angular_speed_deg_day * 3600 / 24

    print("--- Comet Positional Data (Angular Motion) ---")
    print(df[['Date', 'RA_DEG', 'DEC_DEG']].to_string(index=False))
    print("\n--- Summary of Angular Motion ---")
    print(f"Net RA change (Westerly): {ra_change:.4f} degrees")
    print(f"Net DEC change (Northerly): {dec_change:.4f} degrees")
    print(f"Average Angular Speed: {avg_angular_speed_deg_day:.4f} degrees per day")
    print(
        f"Average Angular Speed: {avg_angular_speed_arcsec_hour:.2f} arcseconds per hour")

    # # 1a. Eccentricity (EC) for trajectory shape
    # ec_match = re.search(r'EC=\s*([\d\.]+)', horizons_data)
    # eccentricity = float(ec_match.group(1)) if ec_match else "Not Found"
    #
    # # 1b. Non-Gravitational Parameters (A1, A2) for cometary activity
    # a1_match = re.search(r'A1=\s*([\d\.E-]+)', horizons_data)
    # a2_match = re.search(r'A2=\s*([\d\.E-]+)', horizons_data)
    # a1_val = float(a1_match.group(1)) if a1_match else 0.0
    # a2_val = float(a2_match.group(1)) if a2_match else 0.0
    #
    # # --- 2. Extract Ephemeris Table Data (deldot/speed) ---
    #
    # # Find the start and end of the CSV data section
    # start_tag = "$$SOE"
    # end_tag = "$$EOE"
    # start_index = horizons_data.find(start_tag) + len(start_tag)
    # end_index = horizons_data.find(end_tag)
    #
    # # Extract only the CSV data
    # csv_data = horizons_data[start_index:end_index].strip()
    #
    # # Define column names (matching the requested QUANTITIES and format)
    # column_names = [
    #     'Date__(UT)__HR:MN', 'Col2', 'Col3', 'R.A._(ICRF)', 'DEC__(ICRF)',
    #     'T-mag', 'N-mag', 'delta', 'deldot', 'S-O-T,/r', 'S-T-O', 'Cnst', ''
    # ]
    #
    # # Read the CSV data into a DataFrame
    # df = pd.read_csv(
    #     StringIO(csv_data.replace(" ", "")), # Remove extra spaces for cleaner reading
    #     skiprows=0,
    #     header=None,
    #     names=column_names,
    #     index_col=False
    # )
    #
    # # Clean up and select the deldot column
    # df = df.iloc[:, [0, 8]].copy()
    # df.columns = ['Date', 'deldot_km_s']
    # df['deldot_km_s'] = df['deldot_km_s'].astype(float)
    #
    #
    # # --- 3. Interpretation (Conclusion) ---
    #
    # print("--- Extracted Orbital and Activity Parameters ---")
    # print(f"Eccentricity (EC): {eccentricity}")
    # print(f"Non-Gravitational Force A1 (Radial): {a1_val}")
    # print(f"Non-Gravitational Force A2 (Transverse): {a2_val}")
    #
    # print("\n--- Extracted Speed Data (Range-rate relative to Earth) ---")
    # print(df.to_string(index=False))
    #
    # # Trajectory Analysis
    # if eccentricity > 1.0:
    #     print(f"\n✅ Trajectory Analysis: Hyperbolic Orbit (EC = {eccentricity:.3f})")
    #     print("This confirms the object is an **Interstellar Object (3I/ATLAS)** on an **unbound trajectory**, which is the expected behavior for its classification.")
    #
    # # Activity Analysis
    # if a1_val != 0.0 or a2_val != 0.0:
    #     print(f"\n✅ Activity Analysis: Non-Gravitational Forces Detected (A1={a1_val:.2E}, A2={a2_val:.2E})")
    #     print("The non-zero A1 and A2 values confirm **cometary outgassing** is occurring and has been accounted for in this ephemeris. The object is behaving like an active comet.")
    #
    # # Speed Analysis (deldot)
    # initial_speed = df['deldot_km_s'].iloc[0]
    # final_speed = df['deldot_km_s'].iloc[-1]
    #
    # print(f"\n📈 Speed Analysis: Range-rate to Earth (from {initial_speed:.2f} to {final_speed:.2f} km/s)")
    # if initial_speed < 0 and final_speed < 0 and final_speed < initial_speed:
    #     print("The negative range-rate means the comet is **still approaching Earth**. The increasingly negative values show it is **accelerating** towards us in relative speed, which is consistent with its hyperbolic path near the Sun.")