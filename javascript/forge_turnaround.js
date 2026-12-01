/* Keep translated UI separate from model names, prompts, filenames and compiler IDs. */
window.forgeTurnaroundUI = (() => {
    const pairs = {
        "ビュープリセット":"View preset", "カスタム構成":"Custom views", "詳細設定":"Settings",
        "ビュー・詳細設定":"Views and settings", "指示を編集":"Edit instructions", "このビューを保存":"Save this view",
        "生成プリセット":"Generation preset", "新しいプリセット名":"New preset name", "選択中を標準にする":"Set selected as default",
        "プリセットを読み込む":"Load preset", "プリセット名":"Preset name", "プリセットを保存":"Save preset",
        "プリセットを削除":"Delete preset",
        "読み込む":"Load", "標準にする":"Set as default", "削除":"Delete", "保存名":"Save as",
        "編集":"Edit", "生成":"Generate", "ビュー":"Views", "追加参照":"References", "描画設定":"Render settings",
        "プロンプト":"Prompts", "ビュー別":"By view", "部位別":"By part", "共通":"Shared",
        "参照 1":"Reference 1", "参照 2":"Reference 2", "参照 3":"Reference 3",
        "追加の参照画像":"Additional reference", "配置と生成文":"Layout and prompts", "配置ガイド":"Layout guide",
        "編集するビュー":"View to edit", "対象ビュー":"Target view", "配置ガイドを使う":"Use layout guide",
        "Qwen 2.1を適用":"Apply Qwen 2.1", "待機中":"Ready", "完了":"Done", "候補を確認":"Review candidate", "シート":"Sheet",
        "キャラクター参照": "Character reference",
        "標準5面": "Standard 5",
        "全9面": "All 9",
        "顔6面": "Head 6",
        "全身3面": "Body 3",
        "生成するビュー": "Views to generate",
        "顔・正面": "Face · front",
        "顔・左横": "Face · left profile",
        "顔・右横": "Face · right profile",
        "顔・左斜め": "Face · left three-quarter",
        "顔・右斜め": "Face · right three-quarter",
        "顔・背面": "Head · back",
        "全身・正面": "Body · front",
        "全身・左横": "Body · left profile",
        "全身・背面": "Body · back",
        "衣装・正面": "Outfit · front",
        "衣装・背面": "Outfit · back",
        "手": "Hands",
        "履物": "Footwear",
        "全身・左斜め": "Body · left three-quarter",
        "全身・右斜め": "Body · right three-quarter",
        "ビュー別に生成": "Generate views separately",
        "個別画像をシートにも合成": "Also assemble a sheet",
        "衣装・画風・サイズ": "Outfit, style and size",
        "衣装の形": "Clothing shape",
        "手の状態": "Hand covering",
        "足元の状態": "Foot covering",
        "自動配置の基準高": "Auto panel height",
        "サイズを手動で指定": "Set dimensions manually",
        "画風": "Style",
        "追加参照と役割": "Extra references and roles",
        "参照の役割": "Reference role",
        "個別編集・再生成するビュー": "View to edit or regenerate",
        "ビューと部位のプロンプト": "View and part prompts",
        "適用": "Apply",
        "部位": "Part",
        "部位の追加指示": "Part instructions",
        "共通の追加指示・LoRA": "Shared instructions and LoRAs",
        "ガイド・生成文の確認": "Layout guide and final prompts",
        "プレビューを更新": "Update preview",
        "選択ビューを生成": "Generate selected views",
        "生成結果": "Results",
        "選択ビューを再合成": "Reassemble selected views",
        "Forge上部でQwen Image 2.1を選び、Enable Referenceをオンにします。生成設定とseedはtxt2imgの値を使います。": "Select Qwen Image 2.1 at the top of Forge and turn on Enable Reference. Sampling settings and seed come from txt2img.",

        "シートを保存":"Save sheet",
        "三面図グリッドも保存":"Save three-view grid", "無地の白背景で生成":"Generate with a plain white background",
        "生成設定を手動で指定":"Set generation parameters manually", "初期値は正面画像の生成設定です。":"Defaults to the front image’s generation settings.",
        "フォルダー名":"Folder name", "空欄なら日時、同名なら連番":"Blank uses a timestamp. Duplicate names are numbered.",
        "フォルダー名には有効な名前を1つ入力してください。":"Enter a valid folder name.",
        "保存ごとにフォルダーを作成":"Create a folder for each save", "再編集用JSONも保存":"Save editable sheet JSON",
        "再編集用JSONと対応するPNG":"Sheet JSON and matching PNG images", "保存オプション":"Save options",
        "再編集用JSONを1つと、対応するPNGを選んでください。":"Select one sheet JSON and its matching PNG images.",
        "＋ ビューを追加":"+ Add view", "生成モデル":"Generation model",
        "正面の顔":"Front portrait", "画面左へ斜め":"Three-quarter left", "画面右へ斜め":"Three-quarter right",
        "画面左へ真横":"Left-facing profile", "画面右へ真横":"Right-facing profile",
        "この顔だけの追加指示":"Instructions for this portrait", "このビューを生成":"Generate this view",
        "この顔を保存":"Save portrait", "顔の画像を保存しました。":"Portrait saved.",
        "先にこの顔を生成してください。":"Generate this portrait first.",
        "キャラクターシート":"Character Sheet", "キャラクターシートへ送る":"Send to Character Sheet",
        "横・背面の生成モデル":"Model for side and back views",
        "初期値は正面画像のモデル":"Defaults to the front image’s model.",
        "表示言語":"Language", "自動":"Auto", "正面（固定）":"Front (original)",
        "横（画面左向き）":"Side (facing left)", "背面":"Back", "横":"Side",
        "空きコマを生成":"Generate missing views", "中断":"Stop",
        "採用時に自動保存":"Auto-save accepted views", "作業状況":"Status",
        "新しい候補":"Candidate", "候補を採用":"Use candidate", "候補を破棄":"Discard candidate",
        "共通の外観":"Shared appearance", "元のプロンプト・Negative":"Original and negative prompts",
        "元のプロンプト":"Original prompt", "ネガティブプロンプト":"Negative prompt",
        "横だけの追加指示":"Additional side-view instructions", "背面だけの追加指示":"Additional back-view instructions",
        "向きの基本指示・生成に使う全文":"View instructions and final prompt",
        "向きの基本指示":"View instructions", "基本指示を元に戻す":"Restore default instructions",
        "生成に使う全文":"Final prompt", "横だけ生成":"Generate side view", "横だけ再生成":"Regenerate side view",
        "背面だけ生成":"Generate back view", "背面だけ再生成":"Regenerate back view", "このビューを再生成":"Regenerate this view",
        "出力サイズ・生成設定":"Output size and generation settings",
        "幅":"Width", "高さ":"Height", "ステップ数":"Steps", "サンプラー":"Sampler", "スケジューラー":"Scheduler",
        "再生成時に採用画像のseedを使う":"Reuse the accepted image’s seed",
        "保存した三面図を開く":"Open a saved sheet", "保存したフォルダー":"Saved sheet folder",
        "このシートを開く":"Open sheet", "選択画像を取り込む":"Import selected image",
        "選んだ画像をキャラクター参照に使う":"Use the selected image as the character reference",
        "新しいキャラクターシートを開始しますか？ 未保存のシートは置き換わります。":"Start a new sheet? This will replace the unsaved sheet.",
        "画像を拡大":"Enlarge image", "閉じる":"Close", "保存先":"Save to",
        "保存先を変更":"Change folder", "三面図の保存先フォルダー":"Character Sheet output folder",
        "正面を取り込みました。":"Front image imported.", "生成情報の不足分は現在のtxt2img設定です。":"Missing generation settings were taken from txt2img.",
        "モデルを特定できません。横・背面の生成モデルを選んでください。":"Model unavailable. Select a model for the side and back views.",
        "横・背面の生成モデルを選んでください。":"Select a model for the side and back views.",
        "横・背面の生成モデルを選び直してください。":"Select an available model for the side and back views.",
        "横と背面は採用済みです。":"Both views are already accepted.",
        "候補を採用しました。":"Candidate accepted.", "候補を破棄しました。":"Candidate discarded.",
        "先に正面画像を送ってください。":"Send a front image first.", "比較中の候補がありません。":"There is no candidate to compare.",
        "先に候補を採用または破棄してください。":"Accept or discard the current candidate first.",
        "選択した画像を確認してください。":"Check the selected image.",
        "生成結果から正面に使う画像を1枚選んでください。":"Select one generated image for the front view.",
        "グリッドや補助画像は選べません。生成画像を1枚選んでください。":"Select one generated image instead of a grid or auxiliary image.",
        "横を生成中…":"Generating the side view…", "背面を生成中…":"Generating the back view…",
        "横の候補を比較してください。":"Compare the side-view candidate.", "背面の候補を比較してください。":"Compare the back-view candidate.",
        "横を採用しました。":"Side view accepted.", "背面を採用しました。":"Back view accepted.",
        "横の生成を停止しました。":"Side-view generation stopped.", "背面の生成を停止しました。":"Back-view generation stopped.",
        "採用中の画像と編集内容を保存しました。":"Sheet saved.", "保存した三面図を開きました。":"Saved sheet opened.",
        "自動保存しました。":"Auto-saved.", "自動保存できませんでした。":"Auto-save failed.",
        "生成を中断しました。":"Generation interrupted.", "生成に失敗しました。":"Generation failed.",
        "シートのサイズが上限を超えています。基準高を下げるか、合成をオフにしてください。":"The sheet exceeds the size limit. Reduce Auto panel height or turn off Also assemble a sheet.",
        "幅と高さは8の倍数で指定してください。":"Use multiples of eight for width and height.",
        "LoRA が見つかりません:":"LoRA not found:", "正面の画像を選んでください。":"Select a front image.",
        "保存したシートのフォルダーを1つ選んでください。":"Choose one saved sheet folder.",
        "このシート形式は読み込めません。":"Unsupported sheet format.",
        "採用画像と生成情報の組み合わせが一致しません。":"Images and generation records do not match.",
        "txt2img の生成結果を取得できません。Forge Neo の画面構成を確認してください。":"The txt2img gallery is unavailable. Check the Forge Neo layout."
    };
    const reverse = new Map(Object.entries(pairs).map(([ja,en]) => [en,ja]));
    const preference = "forge.turnaround.language";
    let mode = "auto";
    try { mode = localStorage.getItem(preference) || "auto"; } catch {}
    let english = false;
    const help = [
        ["#forge_turnaround_language","自動はForgeの表示言語に従います。","Auto follows the Forge language."],
        ["#forge_qwen_preset","選んだモデル構成と生成設定をForgeに適用します。","Apply the selected model and sampling settings in Forge."],
        ["#forge_qwen_delete_profile","選択中の保存設定を削除します。同梱のKleinプリセットは初期値に戻ります。","Delete the saved settings. For the bundled Klein preset, this restores its defaults."],
        ["#forge_qwen_store_profile","保存名を入れると新規保存します。空欄にすると、選択中のユーザープリセットか同梱のKleinプリセットを更新します。","Enter a new name, or leave it empty to update the selected user preset or bundled Klein preset."],
        ["#forge_qwen_generate","Forge上部でQwen 2.1またはKleinを選び、そのモデルのEnable Referenceをオンにして、選んだビューを生成します。","Select Qwen 2.1 or Klein in Forge, enable reference conditioning for that model, and generate the selected views."],
        ["#forge_qwen_stop","このシートの生成を中断します。","Stop generation for this sheet."],
        [".qwen-drop","画像ファイルをここへドロップするか、クリックして選びます。","Drop an image file here, or click to choose one."],
        ["#forge_qwen_view_presets","この組み合わせをビュー選択に反映します。あとから個別に変更できます。","Select this set of views, then adjust individual views."],
        ["#forge_qwen_batch","オンにすると各ビューを1枚ずつ生成します。オフでは1枚のシートを生成します。","Generate one image per view when enabled, or one complete sheet when disabled."],
        ["#forge_qwen_layout","配置ガイド画像もモデルに渡し、選んだビューの配置を指示します。","Send the layout guide to the model along with the selected references."],
        ["#forge_qwen_combine","個別生成が完了したら、各画像を1枚のシートにまとめます。","Assemble the individual images into a sheet after generation."],
        ["#forge_qwen_auto","採用した画像をForgeの出力先に保存します。","Save accepted images to the configured Forge output folder."],
        ["#forge_qwen_save","採用済みの生成結果を保存します。","Save the accepted results."],
        ["#forge_qwen_assemble","採用済みの画像を使ってシートを組み直します。","Rebuild the sheet from accepted views without sampling again."],
        ["#forge_qwen_views","クリックして生成するビューを追加・解除します。","Click to include or remove a view."],
        ["#forge_qwen_retry","対象ビューだけを生成します。採用済みの画像があれば候補と比較できます。","Generate only the target view. Compare the candidate with the accepted image."],
        ["#forge_qwen_gallery","個別画像をクリックすると、再生成と編集の対象になります。","Click an individual result to select it for regeneration and prompt editing."],
        ["#forge_qwen_apply","このビューの基本指示に編集内容を反映します。","Apply these instructions to this view."],
        ["#forge_qwen_reset","このビューの基本指示を初期値に戻します。","Restore the default instructions for this view."],
        [".qwen-role","参照画像から引き継ぐ部位を選びます。","Choose which features to take from this reference."]
    ];
    function t(text) {
        const ja = reverse.get(text) || text;
        return english ? pairs[ja] || text : ja;
    }
    function translate(root) {
        if (!root) return;
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
        let node;
        while ((node = walker.nextNode())) {
            if (node.parentElement?.closest("textarea, pre, code, [role=listbox], .qwen-destination, output")) continue;
            const raw=node.data.trim(), translated=t(raw);
            if (raw && raw!==translated) node.data=node.data.replace(raw,translated);
        }
    }
    function topButton() {
        return [...gradioApp().querySelectorAll("#tabs > .tab-nav button, #tabs > div[role=tablist] button")]
            .find(b=>b.getAttribute("aria-controls")==="tab_forge_turnaround" || ["キャラクターシート","Character Sheet"].includes(b.textContent.trim()));
    }
    function language() {
        const locale = typeof opts !== "undefined" && opts.localization;
        const ja = locale ? /日本|japan|(?:^|[._ -])ja(?:$|[._ -])/i.test(locale)
                          : /[ぁ-ゖァ-ヺ]/.test(Object.values(window.localization || {}).slice(0,100).join(""));
        return mode==="en" || (mode==="auto" && !ja) ? "en" : "ja";
    }
    function reopenDropdown(event) {
        const input = event.target.closest(".qwen-dropdown input[aria-expanded='false']");
        if (input && input.getRootNode().activeElement === input) {
            // Gradio opens on focus. Escape closes the list without moving focus.
            input.blur();
            input.focus({preventScroll: true});
        }
    }
    function update() {
        const app=gradioApp(), panel=app.querySelector("#tab_forge_turnaround");
        if (!panel) return;
        const lang=language();
        english=lang==="en";
        panel.addEventListener("pointerdown", reopenDropdown);
        const selector=panel.querySelector("#forge_turnaround_language");
        if (selector) {
            selector.value=mode;
            selector.onchange=()=>{
                mode=selector.value;
                try {localStorage.setItem(preference,mode);} catch {}
                update();
            };
        }
        const signal=panel.querySelector("#forge_qwen_locale_value textarea, #forge_qwen_locale_value input");
        if(signal && signal.value!==lang && panel.querySelector("[data-qwen-restored]")) {
            signal.value=lang;
            signal.dispatchEvent(new Event("input",{bubbles:true}));
        }
        translate(panel); translate(topButton());
        for (const input of panel.querySelectorAll(".qwen-dropdown input[aria-label]")) {
            const label = t(input.getAttribute("aria-label"));
            if (label !== input.getAttribute("aria-label")) input.setAttribute("aria-label", label);
        }
        const grid = panel.querySelector("#forge_qwen_gallery .grid-container");
        const map = panel.querySelector("#forge_qwen_gallery_map [data-qwen-cells]");
        if (grid && map) {
            const cells = JSON.parse(map.dataset.qwenCells);
            const full = map.dataset.sheet === "1";
            grid.closest("#forge_qwen_output").classList.toggle("qwen-sheet-visible",full);
            arrangeCards(grid, cells);
            grid.querySelectorAll(".thumbnail-lg").forEach((card,i) => card.classList.toggle("qwen-extra-view",full && !cells[i]));
            const picture = panel.querySelector("#forge_qwen_sheet_preview img");
            if (full && picture) picture.onclick = event => {
                const rect = picture.getBoundingClientRect();
                const scale = Math.min(rect.width / picture.naturalWidth, rect.height / picture.naturalHeight);
                const x = (event.clientX-rect.left-(rect.width-picture.naturalWidth*scale)/2)/scale;
                const y = (event.clientY-rect.top-(rect.height-picture.naturalHeight*scale)/2)/scale;
                const index = cells.findIndex(box=>box && x>=box[0] && x<box[2] && y>=box[1] && y<box[3]);
                if (index >= 0) grid.querySelectorAll(".thumbnail-lg")[index]?.click();
            };
        }
        for (const [selector,jaText,enText] of help) {
            for(const el of panel.querySelectorAll(selector)) {
                const title=english ? enText : jaText;
                if(el.title!==title) el.title=title;
                const drop=el.matches(".qwen-drop") && el.querySelector("button:has(input[type=file]), button.upload-container, button.upload");
                if(drop) {
                    if(drop.title!==title) drop.title=title;
                    const label=english ? "Drop or choose an image" : "画像をドロップ・選択";
                    if(drop.dataset.dropLabel!==label) drop.dataset.dropLabel=label;
                    if(drop.getAttribute("aria-label")!==label) drop.setAttribute("aria-label",label);
                }
            }
        }
        const output=panel.querySelector("#forge_qwen_status output");
        if(output) {
            const raw=output.dataset.message || "待機中";
            const txt=raw.split(/( · | )/).map(t).join("");
            if(output.textContent!==txt) output.textContent=txt;
            if(output.title!==txt) output.title=txt;
        }
        const folder=panel.querySelector("#forge_qwen_folder_info");
        if(folder && typeof opts!=="undefined"){
            const dest=opts.forge_turnaround_folder || opts.outdir_samples || opts.outdir_txt2img_samples;
            if(dest && folder.textContent!==t("保存先")+" · "+dest) folder.textContent=t("保存先")+" · "+dest;
        }
        const row=app.querySelector("#image_buttons_txt2img"), trigger=panel.querySelector("#forge_turnaround_import");
        if(!row || !trigger) return;
        let send=row.querySelector("#forge_turnaround_send");
        if(!send) {
            send=document.createElement("button"); send.id="forge_turnaround_send";send.type="button";
            const neighbor = row.querySelector("button.tool");
            send.className = neighbor?.className || "tool";
            send.textContent = "🪪";
            send.onclick=()=>{
                if (panel.querySelector("#forge_qwen_reference img") && !confirm(t("新しいキャラクターシートを開始しますか？ 未保存のシートは置き換わります。"))) return;
                trigger.click();
            };
            (neighbor?.parentElement || row).append(send);
        }
        const label = t("キャラクターシートへ送る");
        if (send.getAttribute("aria-label") !== label) send.setAttribute("aria-label", label);
        const hint = label + " · " + t("選んだ画像をキャラクター参照に使う");
        if (send.title !== hint) send.title = hint;
    }
    function arrangeCards(grid, cells) {
        const cards = [...grid.querySelectorAll(".thumbnail-lg")];
        if (cards.length !== cells.length) return;
        const positioned = cells.length && cells.every(Boolean);
        const starts = axis => [...new Set(cells.map(box => box[axis]))].sort((a,b)=>a-b);
        const xs = positioned ? starts(0) : [], ys = positioned ? starts(1) : [];
        grid.classList.toggle("qwen-positioned", Boolean(positioned));
        grid.classList.toggle("qwen-multirow", ys.length > 1);
        const mixed = positioned && cells.length !== xs.length * ys.length;
        grid.classList.toggle("qwen-mixed", Boolean(mixed));
        if (positioned) {
            grid.closest("#forge_qwen_gallery").style.setProperty("--qwen-columns", xs.length);
            grid.style.setProperty("--qwen-rows", ys.length);
        }
        const lines = axis => [...new Set(cells.flatMap(box => [box[axis],box[axis+2]]))].sort((a,b)=>a-b);
        const xLines = mixed ? lines(0) : [], yLines = mixed ? lines(1) : [];
        const sizes = a => a.slice(1).map((v,i)=>"minmax(0,"+(v-a[i])+"fr)").join(" ");
        grid.style.gridTemplateColumns = sizes(xLines);
        grid.style.gridTemplateRows = sizes(yLines);
        cards.forEach((card, i) => {
            const track = (coords, low, high) => {
                const first = coords.indexOf(low);
                const count = coords.filter(x => x >= low && x < high).length;
                return (first+1) + " / span " + count;
            };
            card.style.gridColumn = positioned ? track(mixed ? xLines : xs, cells[i][0], cells[i][2]) : "";
            card.style.gridRow = positioned ? track(mixed ? yLines : ys, cells[i][1], cells[i][3]) : "";
        });
    }
    function zoom(index) {
        const card=gradioApp().querySelectorAll("#forge_qwen_gallery .thumbnail-lg")[index];
        const source=card?.querySelector("img");
        if(!source) return;
        const dialog=document.createElement("dialog"), photo=new Image(), close=document.createElement("button");
        dialog.className="qwen-lightbox";
        photo.src=source.currentSrc || source.src;
        photo.alt=card.querySelector(".caption-label")?.textContent || source.alt;
        dialog.setAttribute("aria-label",photo.alt || t("画像を拡大"));
        close.type="button"; close.textContent=t("閉じる"); close.onclick=()=>dialog.close();
        dialog.onclick=e=>{if(e.target===dialog)dialog.close();};
        dialog.onclose=()=>dialog.remove();
        dialog.append(close,photo); document.body.append(dialog); dialog.showModal();
    }
    const settingsKey = "forge-character-sheet.settings.v1";
    function preferences() {
        try { return JSON.parse(localStorage.getItem(settingsKey)) || {}; } catch { return {}; }
    }
    function remember(key, value, entry) {
        try {
            const settings = preferences();
            if (entry !== undefined) {
                const group = {...settings[key]};
                if (value === null) delete group[entry];
                else group[entry] = value;
                settings[key] = group;
            } else settings[key] = value;
            localStorage.setItem(settingsKey, JSON.stringify(settings));
        } catch {}
        return [];
    }
    return {update,topButton,zoom,preferences,remember,language};
})();
function forgeTurnaroundSelection(gallery, info) {
    let index=selected_gallery_index_id("txt2img_gallery");
    if(index<0 && gallery?.length===1) index=0;
    return [index>=0 && gallery?.[index] ? [gallery[index]] : [],info,index];
}
function forgeTurnaroundOpen() {forgeTurnaroundUI.topButton()?.click();return [];}
(typeof onAfterUiUpdate==="function" ? onAfterUiUpdate : onUiUpdate)(forgeTurnaroundUI.update);
if(typeof onOptionsAvailable==="function") onOptionsAvailable(forgeTurnaroundUI.update);
if(typeof onOptionsChanged==="function") onOptionsChanged(forgeTurnaroundUI.update);
