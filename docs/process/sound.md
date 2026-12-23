# Sound

**What this step does:** makes the film feel like a place.

There is no music, no narration and no dialogue. Everything you hear is one of 289 short effects, generated with ElevenLabs from written prompts and then placed and mixed by code.

## Sound follows the picture

The sound uses data from the scene:

- **The crowd** gets louder as the camera comes closer and as more people arrive. The code adds up the distance from the camera to every figure.
- **Houses** that rise between seconds 31 and 44 each have a time and a place on screen, so their sounds come from the left or the right at the right moment.
- **Cloth, rubble and wings** are placed at the seconds when they happen.

Each effect is measured and set to a target loudness, so a badly recorded file cannot stand out.

## Problems and solutions

- **Footsteps were too loud and the crowd too thin.** Many layers of similar sounds were added, and footsteps now always stay below the crowd.
- **The crowd sounded like hiss.** Measuring the files showed that they contained almost no human voice. They were replaced with a soft murmur of many people in remembrance, blurred on purpose so that no words can be made out.
- **The modern city was too quiet.** It now has traffic, a low hum and wind that open up as the camera pulls back.

A script checks every file for silence, distortion and anything that sounds like clear speech.

**In the repository:** [`audio/effects.py`](../../audio/effects.py) holds the prompts, [`arrangement.py`](../../audio/arrangement.py) the placement, [`mix.py`](../../audio/mix.py) the mixer. The sound files themselves are not included.

---

[← Color grade](9-color-grade.md) · [All steps](README.md) · [Back to the start](../../README.md)
