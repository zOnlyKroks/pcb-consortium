"""
ADS1293 Data Logger and Analyzer
Captures ECG data and performs statistical analysis
"""

import serial
import serial.tools.list_ports
import sys
import time
import numpy as np

def list_ports():
    """List available COM ports"""
    ports = serial.tools.list_ports.comports()
    print("\nAvailable COM ports:")
    for i, port in enumerate(ports):
        print(f"  {i+1}. {port.device} - {port.description}")
    return ports

def capture_data(port, baud_rate=921600, num_samples=3200):
    """Capture data samples from serial port"""
    print(f"\nConnecting to {port}...")

    try:
        ser = serial.Serial(port, baud_rate, timeout=2)
        print("Connected!")

        # Wait for initialization
        print("Waiting 3 seconds for device initialization...")
        time.sleep(3)
        ser.reset_input_buffer()

        print(f"\nCapturing {num_samples} samples...")
        samples = []
        timestamps = []
        skipped = 0

        while len(samples) < num_samples:
            if ser.in_waiting:
                try:
                    line = ser.readline().decode('utf-8', errors='ignore').strip()

                    # Parse CSV: t_ms,code_ch1,leadI_mV,leadII_mV
                    if ',' in line:
                        parts = line.split(',')
                        if len(parts) >= 4 and not line.startswith('#'):
                            try:
                                timestamp = int(parts[0])
                                value = int(parts[1])

                                timestamps.append(timestamp)
                                samples.append(value)

                                # Progress indicator
                                if len(samples) % 50 == 0:
                                    print(f"  Captured {len(samples)}/{num_samples} samples...")
                            except ValueError:
                                skipped += 1
                except Exception as e:
                    skipped += 1

        ser.close()
        print(f"\nCapture complete! ({skipped} lines skipped)")

        return np.array(timestamps), np.array(samples)

    except Exception as e:
        print(f"Error: {e}")
        return None, None

ADC_MAX = 0xC35000          # R2 = 5, R3 = 16 (firmware setting)
VREF_MV = 2400.0
INA_GAIN = 3.5


def code_to_mv(code):
    """Offset-binary code -> input-referred mV (datasheet equation 13)."""
    return (np.asarray(code, dtype=float) / ADC_MAX - 0.5) * 2 * VREF_MV / INA_GAIN


def analyze_data(timestamps, samples):
    """Analyze captured Lead I codes"""
    mv = code_to_mv(samples)
    print("\n" + "=" * 60)
    print("DATA ANALYSIS (Lead I, unfiltered)")
    print("=" * 60)
    print(f"Samples: {len(mv)}")
    print(f"Min / max: {mv.min():.3f} / {mv.max():.3f} mV")
    print(f"Mean (electrode offset): {mv.mean():.3f} mV")
    print(f"Std: {mv.std():.4f} mV   peak-to-peak: {np.ptp(mv):.4f} mV")

    clip = np.sum(np.abs(mv) > 380)
    print(f"Near +-400 mV input limit: {clip} samples" + ("  <-- clipping" if clip else ""))

    if len(timestamps) > 1:
        span = (timestamps[-1] - timestamps[0]) / 1000.0
        fs = (len(timestamps) - 1) / span
        print(f"Sample rate: {fs:.1f} Hz over {span:.2f} s")
        x = mv - mv.mean()
        spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) * 4 / len(x)
        f = np.fft.rfftfreq(len(x), 1 / fs)
        print("Largest spectral components (amplitude):")
        for i in np.argsort(spec)[::-1][:5]:
            print(f"  {f[i]:6.2f} Hz  {spec[i]:.4f} mV")
        k50 = np.argmin(np.abs(f - 50))
        print(f"50 Hz mains: {spec[max(k50-2,0):k50+3].max():.4f} mV")


if __name__ == "__main__":
    print("="*60)
    print("ADS1293 DATA LOGGER AND ANALYZER")
    print("="*60)

    # List and select port
    ports = list_ports()

    if not ports:
        print("No COM ports found!")
        sys.exit(1)

    if len(sys.argv) > 1:
        port = sys.argv[1]
    else:
        print("\nEnter COM port number (or full port name): ", end='')
        selection = input().strip()

        try:
            port_num = int(selection)
            if 1 <= port_num <= len(ports):
                port = ports[port_num - 1].device
            else:
                print("Invalid port number!")
                sys.exit(1)
        except ValueError:
            port = selection

    # Capture data
    timestamps, samples = capture_data(port, num_samples=3200)

    if samples is not None and len(samples) > 0:
        # Analyze
        analyze_data(timestamps, samples)

        # Save to file
        filename = f"ecg_data_{int(time.time())}.csv"
        print(f"\n--- Saving Data ---")
        print(f"Saving to {filename}...")
        np.savetxt(filename, np.column_stack((timestamps, samples)),
                   delimiter=',', header='timestamp_ms,code_ch1', comments='', fmt='%d')
        print("Saved!")
    else:
        print("Failed to capture data!")
