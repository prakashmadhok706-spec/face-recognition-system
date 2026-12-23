export interface GPSCoords {
  latitude: number;
  longitude: number;
  accuracy: number;
  timestamp: number;
}

// A Wi-Fi estimate can arrive before a more precise fix. Retry briefly without
// reusing a cached position or changing the institution's accuracy limit.
export async function getFreshLocation(
  maxError: number,
  signal: AbortSignal,
  onReading: (coords: GPSCoords) => void,
): Promise<GPSCoords> {
  if (!navigator.geolocation) throw new Error('Location is not available on this device.');
  let best = Infinity;
  const deadline = Date.now() + 15000;
  for (let attempt = 0; attempt < 6 && Date.now() < deadline; attempt++) {
    signal.throwIfAborted();
    try {
      const pos = await new Promise<GeolocationPosition>((resolve, reject) => {
        navigator.geolocation.getCurrentPosition(resolve, reject, {
          enableHighAccuracy: true,
          maximumAge: 0,
          timeout: Math.max(1, Math.min(5000, deadline - Date.now())),
        });
      });
      signal.throwIfAborted();
      const { latitude, longitude, accuracy } = pos.coords;
      if (Number.isFinite(accuracy) && accuracy > 0 && Date.now() - pos.timestamp <= 10000) {
        const reading = { latitude, longitude, accuracy, timestamp: pos.timestamp };
        if (accuracy < best) {
          best = accuracy;
          onReading(reading);
        }
        if (accuracy <= maxError) return reading;
      }
    } catch (error) {
      signal.throwIfAborted();
      if ((error as GeolocationPositionError).code === 1) {
        throw new Error('Location permission denied. Allow location access and retry.');
      }
    }
    if (attempt < 5 && Date.now() < deadline) {
      await new Promise(resolve => setTimeout(resolve, Math.min(2000, deadline - Date.now())));
    }
  }
  signal.throwIfAborted();
  if (Number.isFinite(best)) {
    throw new Error(`Best location accuracy was ±${Math.ceil(best)} m. This campus requires ±${maxError} m or better. Retry near a window or use a GPS-enabled phone.`);
  }
  throw new Error('No fresh location was available. Check location services and try again.');
}
