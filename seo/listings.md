# Listings copy

Ready to paste. Nothing here has been posted.

## Comfy Registry / ComfyUI Manager

There is no separate description field: both read `description` and `[tool.comfy] DisplayName` from
`pyproject.toml`, so the listing changes when a new version is published.

- Display name: `OmniChar: Consistent Characters (.char)`
- Description: `Load and build consistent characters across FLUX.2, Krea 2 and MiniMax H3 from one .char file: reference images, trained LoRA and voice.`

## GitHub About

```
ComfyUI custom node for consistent characters: load one .char into FLUX.2, Krea 2, MiniMax H3 and more. Reference images, trained LoRA and voice in one file.
```

## awesome-comfyui entry

```markdown
- [ComfyUI-OmniChar](https://github.com/omnichar/ComfyUI-Omnichar) - Consistent characters from one `.char` file: reference images for FLUX.2 Klein and MiniMax H3 (with voice), plus a trained LoRA for FLUX.2 dev and Krea 2.
```

## r/comfyui post (draft)

**Title:** ComfyUI-OmniChar: one .char file for consistent characters across FLUX.2, Krea 2 and MiniMax H3

**Body:**

> ComfyUI-OmniChar is an open-source custom node pack for keeping a character consistent across
> models. You build a character once (a few face, body and clothing references plus a description)
> and save it as a `.char` file. The same file then drives:
>
> - FLUX.2 Klein 9B / 4B, with the references as latents
> - MiniMax H3, with the references in numbered slots, and the character's voice for dialogue shots
> - FLUX.2 dev and Krea 2 through a LoRA stored in the file (partial support for Z-Image Turbo)
>
> Reference order is kept, so "the jacket from image 2" means the same picture every time, and the
> Decode node outputs a character sheet so you can see what the model is getting. Example workflows
> are in the repo.
>
> Install from ComfyUI Manager (search "OmniChar") or clone into `custom_nodes`. GPL-3.0; the
> `.char` reader (`omnichar-sdk`) is Apache-2.0.
>
> Repo: https://github.com/omnichar/ComfyUI-Omnichar
> Train LoRAs for more models: https://www.omnichar.org/lora-training
