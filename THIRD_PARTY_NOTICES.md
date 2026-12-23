# Third-party notices

## cinematic-city-blender

[Prithvi-Web/cinematic-city-blender](https://github.com/Prithvi-Web/cinematic-city-blender). The EXR reader, the denoiser call, the haze integrator and the grade in `pipeline/look/common.py`, `pipeline/look/atmos.py` and `pipeline/look/comp.py` are adapted from this project. Its licence:

```
MIT License

Copyright (c) 2026 the Cinematic City Blender contributors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

## physika

[voyager-so/physika](https://github.com/voyager-so/physika) runs the house collapse and the dust. It is installed separately by `server/setup.sh` and no part of it is copied into this repository. Its engine and command-line package are dual-licensed under MIT or Apache 2.0; its Blender add-on is GPL 3.0 or later.

## Map data

- Roads and building footprints: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, available under the Open Database License (ODbL).
- Elevation: [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) on AWS, built here from SRTM data courtesy of the U.S. Geological Survey.

The data itself is downloaded by the scripts in `source/data/` and is not stored in this repository.
