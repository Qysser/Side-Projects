# ForestGuard Camera PSRAM — contingency experiment

This side project explores a **temporary fallback** for the Forest Monitor Ground–Air camera when an SD card or working SD interface is unavailable. It is not the preferred permanent image archive and is **not validated flight firmware**.

The AI Thinker ESP32-CAM OV2640 captures JPEG images into PSRAM while the camera remains powered, even if Wi-Fi is temporarily unavailable. After the camera comes back within Wi-Fi range, the desktop adapter can retrieve each JPEG, validate and save it locally, then acknowledge it so that the ESP32 releases that buffer. A power interruption or ESP32 reset destroys all images not yet transferred. The camera has no direct signal from the flight controller; its timer does not know the exact S1 arrival time.

## Files

- [Camera_Timer_Memory/Camera_Timer_Memory.ino](Camera_Timer_Memory/Camera_Timer_Memory.ino): experimental firmware; uses no SD card or custom flash partition.
- Other files in `Camera_Timer_Memory/`: camera model and web preview sources required to compile the sketch.
- [integration/camera_archive.py](integration/camera_archive.py): optional adapter candidate for the Forest Guard desktop branch; it also supports the earlier SD archive endpoint. It imports `camera_capture` and Pillow from that project. **The main app has not adopted it.**
- [integration/test_camera_archive.py](integration/test_camera_archive.py): desktop HTTP tests; they are not physical camera tests.

## Bench check before any flight consideration

1. Open `Camera_Timer_Memory/Camera_Timer_Memory.ino` in Arduino IDE with the **AI Thinker ESP32-CAM** board selected. Set Wi-Fi and a private camera key locally; never commit them. Keep a recoverable copy of the prior camera firmware.
2. Flash the sketch, release IO0, reboot and open Serial Monitor at 115200 baud. Report the full `FG_MEMORY` line. The code logs detected flash, total PSRAM, initially free PSRAM and the image storage limit.
3. Send `S` in Serial Monitor. Confirm `FG_TEST: buffered FG_0000.jpg`; take several photos and observe actual JPEG sizes and how much PSRAM remains.
4. Keep the ESP32 powered. On the same LAN, use the matching `X-Camera-Key` on port 82: `GET /storage`, `GET /files`, `GET /photo?name=FG_0000.jpg`; after saving and validating the image, `POST /ack?name=FG_0000.jpg`. The optional desktop adapter handles these steps.
5. Test power continuity, network reconnection, real photo count and timing on the bench before relying on this fallback in an aircraft.

The timer can be armed via `POST /arm?duration=180&interval=3`, but 60 capture attempts may exceed PSRAM before the drone reaches S1. It stops on the capacity limit and is not an arrival detector. There is no offline video storage.

**Reason this is separate:** the previously tested SD-only sketch failed to mount the card on the user's ESP32-CAM in both SD_MMC and SPI tests, even though Windows could read the FAT32 card. The exact board-side cause is unconfirmed. This fallback does not repair that interface or establish that a flight can retain every photograph.
