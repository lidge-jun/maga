# Notice

OpenGame is Copyright (c) 2026 Byungjun Kim (lidge-jun) and OpenGame contributors, and is released under the [MIT License](LICENSE).

## Example game assets

### `examples/push-it-cat`

The 19 PNG and JPG files in `examples/push-it-cat/starter/public/art/` are **AI-generated** studio illustrations made for this project. They cover the room background, the cat, the owner, the fragile props and the interface pieces. They are owned by the OpenGame project and released under the MIT License.

Copyright protection for AI-generated images differs between countries. The MIT License applies to whatever rights the project holds in them.

Sound effects are synthesized at runtime with the Web Audio API. No audio files are included.

### `examples/cheese-dash`

The 3D scene is procedural Three.js geometry and materials created in code. The 7 WebP interface images in `examples/cheese-dash/starter/public/ui/` were rendered from this project's own Three.js and Canvas code, which is in `examples/cheese-dash/starter/tools/render-ui.html`. They are not AI-generated images.

All sound effects are synthesized at runtime with the Web Audio API. No model or audio files are included. The code and images are released under the MIT License.

## Third-party software

The examples install these packages from npm. They are not copied into this repository.

| Package | License | Used for |
|---|---|---|
| three | MIT | 3D rendering, included in the built games |
| @types/three | MIT | Development only |
| vite | MIT | Development only |
| typescript | Apache-2.0 | Development only |

The OpenGame command line tool uses only the Python standard library and built-in Node.js modules.

## Names

Engine, service and product names mentioned in OpenGame belong to their respective owners. OpenGame is not affiliated with or endorsed by them.
