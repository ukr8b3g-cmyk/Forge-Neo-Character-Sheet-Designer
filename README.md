[日本語](#日本語)

# Forge Neo Character Sheet Designer

**v0.9.2** · Make character reference sheets in Forge Neo with Qwen Image 2.1 or FLUX.2 Klein.

Start with a character reference and generate matching portraits and full-body views. Edit the instructions for any view, regenerate that view, and review the candidate before using it in the sheet.

![Character Sheet tab with a Standard 5 result](docs/screenshots/standard-5.png)

Standard 5 shows two portraits and three full-body views. Select a view below the sheet to make it the target for editing or regeneration.

## Install

Use a Forge Neo build that supports reference images for your chosen model. The extension uses Forge's ImageStitch integration and Python environment. [Forge Neo](https://github.com/Haoming02/sd-webui-forge-classic)

For ComfyUI, see the separate [Qwen Image 2.1 Character Sheet Designer](https://github.com/ukr8b3g-cmyk/Qwen-Image-2.1-Character-Sheet-Designer).

1. Open **Extensions → Install from URL** in Forge Neo.
2. Enter `https://github.com/ukr8b3g-cmyk/Forge-Neo-Character-Sheet-Designer.git` and select **Install**.
3. Restart Forge Neo and open **Character Sheet**.

You can also run this from the Forge Neo installation folder.

```sh
git clone https://github.com/ukr8b3g-cmyk/Forge-Neo-Character-Sheet-Designer.git extensions/Forge-Neo-Character-Sheet-Designer
```

## Models and generation presets

Download the three files for the model you want to use. The Klein preset was tested with the distilled 9B FP8 checkpoint. Sign in to Hugging Face and accept Black Forest Labs' terms on the checkpoint page to download it.

| Forge model folder | FLUX.2 Klein 9B FP8 | Qwen Image 2.1 Turbo |
| --- | --- | --- |
| `models/Stable-diffusion` | [flux-2-klein-9b-fp8.safetensors][klein-model] | [qwen_image_2.1_turbo_int8_convrot.safetensors][qwen-model] |
| `models/text_encoder` | [qwen_3_8b_fp8mixed.safetensors][klein-encoder] | [qwen3vl_8b_int8_convrot.safetensors][qwen-encoder] |
| `models/VAE` | [full_encoder_small_decoder.safetensors][klein-vae] | [qwen_image_2.1_vae_bf16.safetensors][qwen-vae] |

Shared model folders already configured in Forge work too. Refresh Forge's model list after adding files.

- **Klein** — Open **Character Sheet → Settings → Render settings → Generation preset**, select **Klein 9B FP8 · 8 steps**, and click **Load**. It selects the checkpoint, text encoder and VAE listed above and sets **8 steps, CFG 1, Euler, Beta**. Enable **[Klein] Enable Reference** in Forge.
- **Qwen** — Select **Forge · qwen21** and click **Load** to recall your Forge Qwen configuration. On first use, select your checkpoint and both modules at the top of Forge and enable **[Qwen 2.1] Enable Reference**. [Official Qwen model card][qwen-official]
- **Use your own files** — Choose the model family, checkpoint and modules at the top of Forge. In **Render settings**, enter a name and click **Save preset**. To update the selected Klein preset in place, leave **Save as** empty. Deleting your saved override restores the bundled Klein preset. **Forge · klein** recalls the configuration currently saved by Forge for Klein.

## Make a sheet

1. Load the generation preset for your model and turn on its **Enable Reference** setting.
2. Drop an image into **Character reference**, or send a selected result from the **txt2img** gallery.
3. Choose a **View preset** and click **Generate**. Open **+ Add view** to choose the views individually.
4. Select a view to inspect, enlarge, or regenerate. **Save sheet** writes lossless WebP images with Forge generation metadata when available. Set the destination in **Settings → Paths for Saving → Character Sheet output folder**. With the folder setting empty, Forge uses its usual sample output folder.

| Preset | Views | Default generation |
| --- | --- | --- |
| Standard 5 | Front and left portraits, plus front, left, and rear full-body views | One sheet |
| Body 3 | Front, left, and rear full-body views | One sheet |
| Head 6 | Front, left and right profiles, left and right three-quarter views, and rear | Individual views assembled into one sheet |
| All 9 | Head 6 and Body 3 | Individual views assembled into one sheet |

The preset sets the initial value of **Generate views separately**. You can change it after selecting a preset. The view list contains nine options. The older screenshots include dedicated outfit, hand, and footwear views from development builds.

## Interface

### Views

![Views settings](docs/screenshots/views.png)

Pick the views to generate. **Generate views separately** runs one image per view. **Also assemble a sheet** combines those results. **Use layout guide** adds a reference for placement and framing. For characters with a large tail or wings, compare an output with the guide off as well.

### References

![Additional references and reference roles](docs/screenshots/references.png)

Add up to three supplementary images. Choose **Same character**, a face or head reference, or a reference for a specific part such as clothing, hands, or footwear. These roles guide the appearance of the selected views.

### Render settings

![Render settings and generation presets](docs/screenshots/render-settings.png)

Save and load named presets for the Forge model and generation settings. Adjust **Steps**, **CFG**, and the composition size here. **Clothing shape** lets you retain the reference outfit or use **No clothing** for naturally uncovered subjects such as animals. The screenshot also shows the former **Outfit view** control.

If a required size is blank, the extension names the field to fill in. If the combined sheet exceeds the size limit, reduce **Auto panel height** or turn off **Also assemble a sheet**. The extension checks the combined size before starting generation.

### Prompts

![Per-view prompt editor](docs/screenshots/prompts.png)

Edit the instructions for a view, add a directive for a part, or add instructions shared by all views. Use **Apply** to save a per-view edit and **Restore default instructions** to reset that view.

### Layout and prompts

![Layout guide and final prompt preview](docs/screenshots/layout-and-prompts.png)

Open **Layout and prompts** and select **Update preview** to inspect the placement guide and compiled prompt before generating.

### Result actions

![Target selector, regeneration, and save controls](docs/screenshots/result-actions.png)

Choose a **Target view** to regenerate or save that view. Compare a regeneration candidate before accepting it. For individual outputs, **Reassemble selected views** rebuilds the sheet using the accepted images. **Language** offers Auto, English, and Japanese.

## Validation and credits

The v0.9 presets were tested on Windows Forge Neo with Qwen Image 2.1 Turbo. The 21 GPU cases included a wolf character, a four-legged cat, a fox-eared character, and a character in uniform. Individual generation helped keep the six face directions distinct. A 2,304 × 1,024 canvas with **Body 3**, **No clothing**, and the guide off preserved the cat's torso, hind legs, and tail in two tested seeds.

With Klein 9B FP8 at 8 steps, individual generation produced six distinct head views in the horned-character test. Some single-pass Standard 5 sheets repeated rear views or drew height marks beside a figure. If that happens, turn on **Generate views separately** and **Also assemble a sheet**.

The extension builds on [Qwen Image 2.1 Character Sheet Designer v1.5.6](https://github.com/ukr8b3g-cmyk/Qwen-Image-2.1-Character-Sheet-Designer/tree/v1.5.6). See the [bundled component notice](forge_qwen_sheet_core/NOTICE.md) and [license](forge_qwen_sheet_core/LICENSE) for the covered code and guide assets. The screenshots illustrate the interface.

## 日本語

**v0.9.2** · Forge Neoで、Qwen Image 2.1またはFLUX.2 Kleinを使ってキャラクターの設定画を作る拡張です。参照画像から顔と全身を複数の方向で描き、必要なビューだけ指示を直して再生成できます。

### インストール

使用するモデルの参照画像入力に対応したForge Neoを用意します。拡張はForgeのImageStitchとPython環境を使用します。 [Forge Neoのリポジトリ](https://github.com/Haoming02/sd-webui-forge-classic)

ComfyUIで使う場合は、別配布の [Qwen Image 2.1 Character Sheet Designer](https://github.com/ukr8b3g-cmyk/Qwen-Image-2.1-Character-Sheet-Designer) を参照してください。

1. Forge Neoの **Extensions → Install from URL** を開きます。
2. `https://github.com/ukr8b3g-cmyk/Forge-Neo-Character-Sheet-Designer.git` を入力してインストールします。
3. Forge Neoを再起動して、**キャラクターシート**タブを開きます。

コマンドで導入する場合は、Forge Neoのインストールフォルダーで実行します。

```sh
git clone https://github.com/ukr8b3g-cmyk/Forge-Neo-Character-Sheet-Designer.git extensions/Forge-Neo-Character-Sheet-Designer
```

### モデルの入手と切り替え

使いたいモデルの列から3ファイルを用意します。Kleinプリセットで検証したのは蒸留版の9B FP8です。チェックポイントの配布ページでHugging Faceにログインし、Black Forest Labsの利用条件に同意するとダウンロードできます。

| Forgeの配置先 | FLUX.2 Klein 9B FP8 | Qwen Image 2.1 Turbo |
| --- | --- | --- |
| `models/Stable-diffusion` | [flux-2-klein-9b-fp8.safetensors][klein-model] | [qwen_image_2.1_turbo_int8_convrot.safetensors][qwen-model] |
| `models/text_encoder` | [qwen_3_8b_fp8mixed.safetensors][klein-encoder] | [qwen3vl_8b_int8_convrot.safetensors][qwen-encoder] |
| `models/VAE` | [full_encoder_small_decoder.safetensors][klein-vae] | [qwen_image_2.1_vae_bf16.safetensors][qwen-vae] |

Forgeに登録済みの共有モデルフォルダーも使えます。ファイルを追加したらForgeのモデル一覧を更新してください。

- **Kleinを使う** — **キャラクターシート → 詳細設定 → 描画設定 → 生成プリセット**で **Klein 9B FP8 · 8 steps** を選び、**読み込む**を押します。表の3ファイルと **8ステップ・CFG 1・Euler・Beta** が一度に選ばれます。Forgeの **[Klein] Enable Reference** をオンにしてください。
- **Qwenに戻す** — **Forge · qwen21** を選んで**読み込む**を押すと、Forgeに保存したQwenの構成が戻ります。初回はForge上部でチェックポイントと追加の2ファイルを選び、**[Qwen 2.1] Enable Reference** をオンにします。 [Qwen公式モデルカード][qwen-official]
- **自分のモデルを使う** — Forge上部でモデル系統、チェックポイント、テキストエンコーダー、VAEを選びます。**描画設定**で保存名を入力して**プリセットを保存**すると、次回からその名前で呼び出せます。Kleinプリセット自体を更新する場合は保存名を空欄にします。保存した変更を削除すると、同梱の初期値に戻ります。**Forge · klein** ではForge本体に保存したKleinの構成を呼び出せます。

### 使い方

1. 使用するモデルの生成プリセットを読み込み、そのモデルの **Enable Reference** をオンにします。
2. **キャラクター参照**に画像をドロップするか、txt2imgの生成結果から**キャラクターシートへ送る**を使います。
3. **ビュープリセット**を選んで**生成**を押します。方向を個別に追加・解除するときは、**＋ ビューを追加**を開きます。
4. 修正したい画像を選び、**このビューを再生成**を押します。候補を採用して**シートを保存**すると、生成情報がある画像はその情報も含めて可逆WebPで保存されます。保存先は **Settings → Paths for Saving → Character Sheet output folder** で指定できます。空欄の場合はForgeの画像出力先を使用します。

| プリセット | 構成 | 初期の生成方法 |
| --- | --- | --- |
| 標準5面 | 顔の正面・左横、全身の正面・左横・背面 | まとめて1枚 |
| 全身3面 | 全身の正面・左横・背面 | まとめて1枚 |
| 顔6面 | 正面、左右の横顔、左右の斜め顔、背面 | ビュー別に生成して合成 |
| 全9面 | 顔6面と全身3面 | ビュー別に生成して合成 |

プリセット選択後に**ビュー別に生成**を切り替えられます。選択肢は9面です。上の開発中の画像には、旧版の衣装・手・履物の専用カットや**衣装の表示**欄も写っています。

### 各画面でできること

- **ビュー**では生成する方向を選び、個別生成・合成・配置ガイドの使用を設定します。 [ビュー選択の画像](docs/screenshots/views.png)
- **追加参照**では3枚まで画像を指定し、同じキャラクター、顔、衣装など、どの部分を参照するか選びます。 [追加参照の画像](docs/screenshots/references.png)
- **描画設定**ではモデル構成と生成設定のプリセットを保存・読み込みできます。ステップ数、CFG、出力サイズもここで調整します。 [描画設定の画像](docs/screenshots/render-settings.png)
- **プロンプト**ではビュー別・部位別・共通の指示を編集できます。ビュー別の指示は**適用**で反映し、**基本指示を元に戻す**で初期化します。 [プロンプト編集の画像](docs/screenshots/prompts.png)
- **配置と生成文**では、生成に使う配置ガイドとプロンプト全文を確認できます。 [プレビューの画像](docs/screenshots/layout-and-prompts.png)
- 結果欄の下では、対象ビューの拡大・再生成・保存ができます。個別生成後は採用済みの画像を再合成でき、表示言語は自動・英語・日本語から選べます。 [結果操作の画像](docs/screenshots/result-actions.png)

入力が必要なサイズ欄が空の場合は、欄の名前を表示します。合成サイズが上限を超える場合は生成前に案内が出ます。**自動配置の基準高**を下げるか、**個別画像をシートにも合成**をオフにしてください。

### 動作確認

WindowsのForge NeoとQwen Image 2.1 Turboで、狼・猫・狐耳・制服の4種類を使い、GPUで21条件を比較しました。顔6面は、個別生成で左右の斜め顔を区別しやすくなりました。四足の猫では、**全身3面・衣装なし・ガイドOFF・幅2,304 × 高さ1,024 px**の設定で、2つのシードとも横向きの胴体・後脚・尾まで収まりました。

Klein 9B FP8の8ステップでは、角のあるキャラクターの顔6面を個別生成で描き分けられました。標準5面を一度に生成すると、背面が重複したり、人物の横に身長目盛りが描かれたりする例がありました。その場合は**ビュー別に生成**と**個別画像をシートにも合成**をオンにしてください。

レイアウトとガイド画像はQwen Image 2.1 Character Sheet Designer v1.5.6をもとにしています。収録コードとガイド素材の出典・適用範囲は、同梱資料を参照してください。 [出典](forge_qwen_sheet_core/NOTICE.md) ／ [ライセンス](forge_qwen_sheet_core/LICENSE)

[klein-model]: https://huggingface.co/black-forest-labs/FLUX.2-klein-9b-fp8
[klein-encoder]: https://huggingface.co/Comfy-Org/Flux-2-Klein-9B/blob/main/split_files/text_encoders/qwen_3_8b_fp8mixed.safetensors
[klein-vae]: https://huggingface.co/black-forest-labs/FLUX.2-small-decoder/blob/main/full_encoder_small_decoder.safetensors
[qwen-official]: https://huggingface.co/Qwen/Qwen-Image-2.1-Turbo
[qwen-model]: https://huggingface.co/Comfy-Org/Qwen-Image-2.1/blob/main/diffusion_models/qwen_image_2.1_turbo_int8_convrot.safetensors
[qwen-encoder]: https://huggingface.co/Comfy-Org/Qwen-Image-2.1/blob/main/text_encoders/qwen3vl_8b_int8_convrot.safetensors
[qwen-vae]: https://huggingface.co/Comfy-Org/Qwen-Image-2.1/blob/main/vae/qwen_image_2.1_vae_bf16.safetensors
