# LoRA training configuration

The configuration is extracted from the original 1,000-row training run. Paths are portable; core training parameters are retained.

| Parameter | Value |
|---|---|
| Method / template | LoRA SFT / qwen3_5 |
| Rank / alpha / dropout | 8 / 16 / 0.05 |
| Learning rate / epochs | 0.0001 / 3 |
| Cutoff length | 1,024 |
| Training batch / accumulation | 2 / 8 |
| Validation fraction | 0.05 |

`dataset_info.example.json` maps instruction -> prompt, input -> query, and **gold_output -> response**. Teacher predictions are retained for analysis, not used as the configured target.

## Use with LLaMA-Factory

1. Install a compatible [LLaMA-Factory](https://github.com/hiyouga/LLaMA-Factory) release in a separate training environment.
2. From this repository root, copy `training/dataset_info.example.json` to `training/dataset_info.json`.
3. Copy `training/lora_sft.example.yaml` to `training/lora_sft.local.yaml`. Set the model path and hardware-specific settings for your environment.
4. Run `llamafactory-cli train training/lora_sft.local.yaml` from the repository root.

The YAML dataset directory is `training`; the mapping's relative path resolves to the included data. Outputs go to ignored `outputs/student-lora`.

The original serving setup used checkpoint-100. No weights are bundled, and a new run is not guaranteed to reproduce its scores. The original training-tool revision and complete checkpoint comparison matrix are not pinned in the retained material. Obtain base weights under their applicable license.
