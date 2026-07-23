# <p align="center"><ins><strong>Slideshow Compiler</strong></ins></p>

<p align="center">
  <img src="Application.png" width="650" alt="Slideshow Compiler Application"/>
</p>

Slideshow Compiler is a desktop application developed to automate the creation of consistent, high-quality slideshow videos from large collections of experimental images.

The project was originally developed to support laboratory investigations into PFAS replacement technologies, where hundreds (and often thousands) of photographs documenting water droplet behaviour on treated surfaces needed to be presented in a clear and consistent format. Manually cropping, aligning and compiling these images into videos was both time-consuming and prone to inconsistencies.

The application streamlines this process by allowing the user to define a region of interest, apply consistent scaling and positioning across every frame, and automatically generate a polished slideshow suitable for presentations, reports or further analysis.

---

## <ins>Features</ins>

- Interactive image and video preview
- Real-time crop region positioning
- Live zoom preview for accurate alignment
- Adjustable zoom size and position with interactive click placement and incremental fine tuning
- 90°, 180° and 270° image rotation
- Automatic slideshow generation
- Configurable frame duration and output FPS
- Output to animated GIF or MP4 video
- Persistent application settings between sessions
- Batch processing of image sequences

---

## <ins>Application Overview</ins>

The application provides a visual workflow for preparing slideshow content before compilation.

Users can:

- Load an image sequence or video.
- Navigate to any frame using the timeline.
- Rotate images where required.
- Position the crop region interactively.
- Fine-tune the crop using both mouse input and numerical controls.
- Preview the exact cropped output before rendering.
- Compile the final slideshow with consistent formatting across every frame.

The live preview system ensures the rendered output closely matches the configuration shown within the application, reducing the need for trial-and-error during compilation.

---

## <ins>Example Output</ins>

<p align="center">
  <img src="Example%20Output.gif" width="320" alt="Example Output"/>
</p>

The generated slideshow maintains a fixed crop region and scale throughout the sequence, allowing changes within the experiment to remain the primary focus rather than distracting camera movement or inconsistent framing.

The output can be generated as either an animated GIF for documentation and presentations, or as an MP4 video suitable for reports and further processing.

---

## <ins>Technical Overview</ins>

The application is written in Python using DearPyGui for the graphical user interface, OpenCV for image and video processing, NumPy for efficient array manipulation, and Pillow for GIF generation.

The rendering pipeline performs the following operations for each frame:

1. Load the source image or video frame.
2. Apply any requested rotation.
3. Calculate the selected crop region.
4. Resize the cropped image to the configured output resolution.
5. Add optional borders and formatting.
6. Encode each processed frame into the selected output format.

The application uses the same rendering pipeline for both the live preview and the final output, ensuring that the compiled slideshow accurately reflects what is shown during editing.

---

## <ins>Future Improvements</ins>

Potential future enhancements include:

- Keyframe-based crop positioning.
- Click-and-drag crop resizing.
- Automatic subject detection for crop placement.
- Preset export and import.
- Additional output formats.
- Hardware accelerated rendering.
- Batch profile management.
- Timeline annotations.
- Automatic image enhancement options.
- Multi-threaded rendering for improved performance.

Although originally developed for laboratory image analysis, the application is equally suitable for any workflow requiring rapid and consistent slideshow generation from large collections of images.
