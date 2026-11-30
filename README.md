[日本語](#日本語)

# Forge Neo Character Sheet Designer

**v0.9.1** · A Forge Neo extension for making character reference sheets with Qwen Image 2.1.

Start with a character reference and generate matching portraits and full-body views. Edit the instructions for any view, regenerate that view, and review the candidate before using it in the sheet.

![Character Sheet tab with a Standard 5 result](docs/screenshots/standard-5.png)

Standard 5 shows two portraits and three full-body views. Select a view below the sheet to make it the target for editing or regeneration.

## Install

Use a [Forge Neo build with Qwen Image 2.1 support](https://github.com/Haoming02/sd-webui-forge-classic). Set up a compatible Qwen checkpoint, text encoder, and VAE in Forge first. The extension uses Forge's existing Qwen reference integration and Python environment.

For ComfyUI, see the separate [Qwen Image 2.1 Character Sheet Designer](https://github.com/ukr8b3g-cmyk/Qwen-Image-2.1-Character-Sheet-Designer).

1. Open **Extensions → Install from URL** in Forge Neo.
2. Enter `https://github.com/ukr8b3g-cmyk/Forge-Neo-Character-Sheet-Designer.git` and select **Install**.
3. Restart Forge Neo and open **Character Sheet**.

You can also run this from the Forge Neo installation folder.

```sh
git clone https://github.com/ukr8b3g-cmyk/Forge-Neo-Character-Sheet-Designer.git extensions/Forge-Neo-Character-Sheet-Designer
```

## Make a sheet

1. Select **Qwen 2.1** in Forge and enable **[Qwen 2.1] Enable Reference**. Load your Forge generation preset if needed.
2. Drop an image into **Character reference**, or send a selected result from the **txt2img** gallery.
3. Choose a **View preset** and click **Generate**. Open **+ Add view** to choose the views individually.
4. Select a view to inspect, enlarge, or regenerate. Use **Save sheet** to write the current results. Set the destination in **Settings → Paths for Saving → Character Sheet output folder**. With the folder setting empty, Forge uses its usual sample output folder.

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

The extension builds on [Qwen Image 2.1 Character Sheet Designer v1.5.6](https://github.com/ukr8b3g-cmyk/Qwen-Image-2.1-Character-Sheet-Designer/tree/v1.5.6). See the [bundled component notice](forge_qwen_sheet_core/NOTICE.md) and [license](forge_qwen_sheet_core/LICENSE) for the covered code and guide assets. The screenshots illustrate the interface.

## 日本語

**v0.9.1** · Forge Neoで、Qwen Image 2.1を使ってキャラクターの設定画を作る拡張です。参照画像から顔と全身を複数の方向で描き、必要なビューだけ指示を直して再生成できます。

### インストール

Qwen Image 2.1に対応するForge Neoと、対応するチェックポイント・テキストエンコーダー・VAEを用意します。 [Forge Neoのリポジトリ](https://github.com/Haoming02/sd-webui-forge-classic)

ComfyUIで使う場合は、別配布の [Qwen Image 2.1 Character Sheet Designer](https://github.com/ukr8b3g-cmyk/Qwen-Image-2.1-Character-Sheet-Designer) を参照してください。

1. Forge Neoの **Extensions → Install from URL** を開きます。
2. `https://github.com/ukr8b3g-cmyk/Forge-Neo-Character-Sheet-Designer.git` を入力してインストールします。
3. Forge Neoを再起動して、**キャラクターシート**タブを開きます。

コマンドで導入する場合は、Forge Neoのインストールフォルダーで実行します。

```sh
git clone https://github.com/ukr8b3g-cmyk/Forge-Neo-Character-Sheet-Designer.git extensions/Forge-Neo-Character-Sheet-Designer
```

### 使い方

1. Forge上部で **Qwen 2.1** を選び、**[Qwen 2.1] Enable Reference** をオンにします。
2. **キャラクター参照**に画像をドロップするか、txt2imgの生成結果から**キャラクターシートへ送る**を使います。
3. **ビュープリセット**を選んで**生成**を押します。方向を個別に追加・解除するときは、**＋ ビューを追加**を開きます。
4. 修正したい画像を選び、**このビューを再生成**を押します。候補と見比べ、採用してから**シートを保存**します。保存先は **Settings → Paths for Saving → Character Sheet output folder** で指定できます。空欄の場合はForgeの画像出力先を使用します。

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

レイアウトとガイド画像はQwen Image 2.1 Character Sheet Designer v1.5.6をもとにしています。収録コードとガイド素材の出典・適用範囲は、同梱資料を参照してください。 [出典](forge_qwen_sheet_core/NOTICE.md) ／ [ライセンス](forge_qwen_sheet_core/LICENSE)
