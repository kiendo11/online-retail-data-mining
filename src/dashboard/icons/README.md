# Local Lucide icons

SVG assets from https://github.com/lucide-icons/lucide/tree/main/icons.
`triangle-alert.svg` comes from tag `0.468.0` (the requested icon name).
See `LICENSE` for Lucide and inherited Feather license notices.

The application reads only allowlisted assets through `src/dashboard/icons.py`,
validates SVG elements and attributes, and normalizes stroke width to 1.9.
No external image references, scripts, runtime downloads or CDN are used.
Button icons use CSS masks and inherit text color; native Streamlit callbacks,
button names and keyboard navigation are preserved.
