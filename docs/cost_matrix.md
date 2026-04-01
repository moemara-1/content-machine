# Cost Matrix

## Script Generation And Scoring

- Cheapest viable option: template plus heuristic generation and scoring inside Python
- Better paid option: low-cost LLM for ideation plus premium model for final script polish
- Recommended v1 option: low-cost LLM or strong small model for ideation, heuristic scoring with optional second-opinion LLM rerank
- Tradeoffs: cheapest path is controllable but less surprising; paid polish improves punch and phrasing

## Voice

- Cheapest viable option: open-source local TTS or stub for offline planning
- Better paid option: ElevenLabs-class emotional TTS
- Recommended v1 option: low-cost reliable TTS with 3-5 locked recurring voices
- Tradeoffs: premium voices improve watchability fast, but recurring character voice consistency matters more than endless experimentation

## Image And Scene Assets

- Cheapest viable option: reusable background packs and prebuilt character sheets
- Better paid option: image model with style-locked turnarounds and environment variants
- Recommended v1 option: reusable character rig references plus limited paid image generation for hero expressions
- Tradeoffs: generated variety is useful, but too much variation hurts brand consistency

## Animation And Lip-Sync

- Cheapest viable option: pseudo-3D templates, expression swaps, zooms, pans, and simple lip-sync
- Better paid option: higher-fidelity reusable rigs and better motion layers
- Recommended v1 option: cheap-mode first for testing, balanced mode for winners
- Tradeoffs: animation quality matters, but concept clarity and social conflict usually matter more early

## Rendering

- Cheapest viable option: FFmpeg-based assembly with subtitles and reused shots
- Better paid option: richer compositing stack with better effects and motion graphics
- Recommended v1 option: FFmpeg or MoviePy assembly with reusable templates
- Tradeoffs: simple assembly is very cheap and automatable, but premium polish needs more compositing control

## Publishing

- Cheapest viable option: scheduler or browser automation fallback
- Better paid option: official API or approved partner tooling
- Recommended v1 option: provider chain with API first, browser fallback second
- Tradeoffs: browser automation is flexible but fragile; API access is cleaner but may be constrained

## Storage And Jobs

- Cheapest viable option: JSON files on disk
- Better paid option: Postgres plus Redis queue
- Recommended v1 option: JSON repositories until volume or concurrency hurts
- Tradeoffs: files are easy to inspect; databases win later on analytics depth and concurrent workers
