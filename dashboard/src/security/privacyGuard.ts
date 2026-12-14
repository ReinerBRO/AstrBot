export type PrivacyFinding =
    | 'phone number'
    | 'email address'
    | 'ID number'
    | 'bank card number'
    | 'API key or token';

const PRIVACY_PATTERNS: Array<[PrivacyFinding, RegExp]> = [
    ['phone number', /(?:\+?86[-\s]?)?1[3-9]\d{9}/],
    ['email address', /[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/i],
    ['ID number', /\b\d{17}[\dXx]\b/],
    ['bank card number', /\b(?:\d[ -]?){13,19}\b/],
    ['API key or token', /(?:api[_-]?key|access[_-]?token|secret[_-]?key|sk-[A-Za-z0-9_-]{16,})\s*[:=]\s*[^\s,;]+/i]
];

export interface PrivacyGuardSettings {
    enabled: boolean;
    mode: 'warn' | 'block';
}

const STORAGE_KEY = 'persbot.privacyGuard.settings';
const DEFAULT_SETTINGS: PrivacyGuardSettings = { enabled: true, mode: 'warn' };

export function getPrivacyGuardSettings(): PrivacyGuardSettings {
    try {
        const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
        return { ...DEFAULT_SETTINGS, ...stored };
    } catch {
        return { ...DEFAULT_SETTINGS };
    }
}

export function savePrivacyGuardSettings(settings: PrivacyGuardSettings): void {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
}

type Box = { x0: number; y0: number; x1: number; y1: number };
type Glyph = { text: string; bbox: Box };
type Line = { words: (Glyph & { symbols?: Glyph[] })[] };
type WorkerOCR = {
    setParameters(params: Record<string, string>): Promise<unknown>;
    recognize(input: HTMLCanvasElement, options: object, output: object): Promise<{
        data: { blocks: { paragraphs: { lines: Line[] }[] }[] }
    }>;
    terminate(): Promise<unknown>;
};
type Engine = { createWorker(langs: string[], mode: number, options: object): Promise<WorkerOCR> };
const assets = new URL(import.meta.env.BASE_URL + 'ocr/', location.origin).href;
let engine: Promise<Engine> | undefined;

function loadEngine() {
    return engine ??= new Promise<Engine>((resolve, reject) => {
        const script = document.createElement('script');
        script.src = assets + 'tesseract.min.js';
        script.onload = () => resolve((window as Window & { Tesseract?: Engine }).Tesseract!);
        script.onerror = () => { engine = undefined; reject(new Error('OCR unavailable')); };
        document.head.append(script);
    });
}

const contextRules: [string, RegExp][] = [
    ['住址', /(?:家庭住址|现住址|居住地址|收货地址|通讯地址|联系地址|户籍地址|住址|地址|homeaddress|shippingaddress|residentialaddress):([^;。\n]{3,100})/gi],
    ['住址', /(?:[\u4e00-\u9fff]{2,8}省)?[\u4e00-\u9fff]{2,8}市(?:[\u4e00-\u9fff]{1,8}[区县])?[\u4e00-\u9fff]{1,12}(?:路|街|巷|大道)\d+号(?:[\dA-Z一二三四五六七八九十]+(?:栋|幢|单元|楼|室))*/gi],
    ['医疗信息', /(?:临床诊断|初步诊断|诊断结果|诊断意见|诊断|病情描述|过敏史|既往史|病史|主诉|处方|用药记录|检查结果|检验结果|患者姓名|患者|血型|血压|血糖|diagnosis|medicalhistory|allergies|medication|patientname):([^;。\n]{1,120})/gi],
    ['医疗信息', /(?:病历号|病案号|就诊卡号|就诊号|住院号|门诊号|医保卡号|patientid|mrn):?([a-z0-9-]{4,40})/gi]
];

const rules: [string, RegExp][] = [
    ...contextRules,
    ['身份证号', /(?<!\d)\d{17}[\dXx](?!\d)/g],
    ['手机号', /(?<!\d)(?:\+?86-?)?1[3-9]\d-?\d{4}-?\d{4}(?!\d)/g],
    ['邮箱', /[\w.%+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}/gi],
    ['疑似银行卡号', /(?<!\d)\d(?:-?\d){12,18}(?![\dXx])/g],
    ['密钥', /sk-[\w-]{16,}|(?:api[_-]?key|access[_-]?token|secret[_-]?key)["']?[:=]["']?([\w./+=-]{6,})/gi],
    ['姓名', /(?:姓名|联系人|请联系|收件人)[:：]?([\u4e00-\u9fff]{2,4})(?=$|[，。；、,;.]|手机|电话)/g]
];

function locate(line: Line) {
    const boxes: Box[] = [];
    let text = '';
    for (const word of line.words) {
        for (const glyph of word.symbols?.length ? word.symbols : [word]) {
            const part = glyph.text.normalize('NFKC').replace(/\s/g, '');
            text += part;
            for (let i = 0; i < part.length; i++) boxes.push(glyph.bbox);
        }
    }
    const hits: (Box & { kind: string })[] = [];
    const taken = new Set<number>();
    for (const [kind, pattern] of rules) {
        for (const match of text.matchAll(pattern)) {
            const end = match.index! + match[0].length;
            const start = end - (match[1] || match[0]).length;
            if (taken.has(start) && taken.has(end - 1)) continue;
            const region = boxes.slice(start, end);
            for (let i = start; i < end; i++) taken.add(i);
            hits.push({ kind, x0: Math.min(...region.map(b => b.x0)), y0: Math.min(...region.map(b => b.y0)),
                x1: Math.max(...region.map(b => b.x1)), y1: Math.max(...region.map(b => b.y1)) });
        }
    }
    return hits;
}

async function scan(canvas: HTMLCanvasElement) {
    let worker: WorkerOCR | undefined;
    let timer: number | undefined;
    let closed = false;
    const timeout = new Promise<never>((_, reject) => {
        timer = window.setTimeout(() => reject(new Error('OCR timeout')), 90000);
    });
    async function recognize() {
        const api = await loadEngine();
        worker = await api.createWorker(['chi_sim', 'eng'], 1, {
            workerPath: assets + 'worker.min.js', corePath: assets + 'tesseract-core-lstm.wasm.js',
            langPath: assets.slice(0, -1), workerBlobURL: false, cacheMethod: 'none'
        });
        if (closed) { await worker.terminate(); throw new Error('Cancelled'); }
        await worker.setParameters({ tessedit_pageseg_mode: '11' });
        const { data } = await worker.recognize(canvas, {}, { blocks: true });
        return data.blocks.flatMap(b => b.paragraphs.flatMap(p => p.lines.flatMap(locate)));
    }
    try { return await Promise.race([recognize(), timeout]); }
    finally { closed = true; clearTimeout(timer); void worker?.terminate(); }
}

type CodeReader = {
    prepareZXingModule(options: { overrides: { locateFile: () => string } }): void;
    readBarcodes(input: ImageData, options: { tryHarder: boolean }): Promise<{
        format: string; position: Record<string, { x: number; y: number }>;
    }[]>;
};
let reader: Promise<CodeReader> | undefined;

async function scanCodes(ctx: CanvasRenderingContext2D) {
    // ZXing WASM 2.2.1, served from the same origin as the OCR models.
    reader ??= new Promise<CodeReader>((resolve, reject) => {
        const script = document.createElement('script');
        script.src = assets + 'zxing-reader.js';
        script.onload = () => {
            const api = (window as Window & { ZXingWASM?: CodeReader }).ZXingWASM;
            if (!api) { reject(new Error('Barcode reader unavailable')); return; }
            api.prepareZXingModule({ overrides: { locateFile: () => assets + 'zxing_reader.wasm' } });
            resolve(api);
        };
        script.onerror = () => { reader = undefined; reject(new Error('Barcode reader unavailable')); };
        document.head.append(script);
    });
    const api = await reader;
    const pixels = ctx.getImageData(0, 0, ctx.canvas.width, ctx.canvas.height);
    const results = await api.readBarcodes(pixels, { tryHarder: true });
    return results.map(({ format, position }) => {
        const corners = Object.values(position);
        return {
            kind: /QR|DataMatrix|Aztec|PDF417/i.test(format) ? '二维码' : '条形码',
            x0: Math.min(...corners.map(p => p.x)), x1: Math.max(...corners.map(p => p.x)),
            y0: Math.min(...corners.map(p => p.y)), y1: Math.max(...corners.map(p => p.y))
        };
    });
}

async function review(canvas: HTMLCanvasElement, kinds: string[], block: boolean) {
    const dialog = document.createElement('dialog');
    dialog.style.cssText = 'margin:auto;padding:22px;border:0;border-radius:16px;width:min(92vw,850px);max-height:94vh;background:white;color:#173849;box-shadow:0 12px 60px #132a4255';
    const title = document.createElement('h3');
    title.textContent = '发现可能的隐私信息 · ' + [...new Set(kinds)].join('、');
    const note = document.createElement('p');
    note.textContent = '请检查打码预览，识别可能遗漏。' + (block ? '当前策略禁止上传未处理的原图。' : '');
    canvas.style.cssText = 'display:block;max-width:100%;max-height:60vh;margin:14px auto;object-fit:contain';
    dialog.append(title, note, canvas);
    for (const [label, action] of [['取消上传','cancel'], ['上传原图','original'], ['打码后上传','masked']]) {
        if (block && action === 'original') continue;
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = label;
        button.style.cssText = 'padding:10px 14px;margin:4px;border-radius:10px;cursor:pointer;background:#edf3f3;color:#174545';
        if (action === 'masked') button.style.cssText += ';background:#066a67;color:white';
        button.onclick = () => dialog.close(action);
        dialog.append(button);
    }
    document.body.append(dialog);
    try {
        const result = new Promise<string>(resolve => {
            dialog.onclose = () => resolve(dialog.returnValue);
        });
        dialog.showModal();
        return await result;
    } finally { dialog.remove(); }
}

async function prepareImage(file: File, block: boolean): Promise<File | null> {
    const canvas = document.createElement('canvas');
    const bitmap = await createImageBitmap(file);
    canvas.width = bitmap.width;
    canvas.height = bitmap.height;
    const ctx = canvas.getContext('2d')!;
    try { ctx.drawImage(bitmap, 0, 0); } finally { bitmap.close(); }
    const [words, codes] = await Promise.all([scan(canvas), scanCodes(ctx)]);
    const hits = [...words, ...codes];
    if (!hits.length) return file;
    for (const { x0, y0, x1, y1 } of codes) {
        ctx.fillStyle = '#334155';
        ctx.fillRect(x0 - 5, y0 - 5, x1 - x0 + 11, y1 - y0 + 11);
    }
    for (const { x0, y0, x1, y1 } of words) {
        const pad = Math.max(3, Math.ceil((y1 - y0) * 0.15));
        const x = x0 - pad, y = y0 - pad, width = x1 - x0 + 2 * pad, height = y1 - y0 + 2 * pad;
        // Collapse the region before enlarging it so fine strokes cannot survive.
        const tiny = document.createElement('canvas');
        tiny.width = Math.max(1, Math.floor(width / height));
        tiny.height = 1;
        tiny.getContext('2d')!.drawImage(canvas, x, y, width, height, 0, 0, tiny.width, 1);
        ctx.fillStyle = '#b6c2c9';
        ctx.fillRect(x, y, width, height);
        ctx.drawImage(tiny, x, y, width, height);
    }
    const action = await review(canvas, hits.map(h => h.kind), block);
    if (!block && action === 'original') return file;
    if (action !== 'masked') return null;
    const blob = await new Promise<Blob | null>(resolve => canvas.toBlob(resolve, 'image/png'));
    if (!blob) throw new Error('Encoding failed');
    return new File([blob], 'redacted.png', { type: 'image/png' });
}

async function checkUpload(file: File): Promise<File | null> {
    const settings = getPrivacyGuardSettings();
    if (!settings.enabled) return file;
    const block = settings.mode === 'block';
    try {
        if (file.type.startsWith('image/') || /\.(png|jpe?g|webp|gif|bmp|avif)$/i.test(file.name)) {
            return await prepareImage(file, block);
        }
        const plain = file.type.startsWith('text/') || /\.(txt|csv|json|md|log|xml|yaml|yml)$/i.test(file.name);
        const sample = plain ? await file.slice(0, 1024 * 1024).text() : '';
        const normalized = (file.name + '\n' + sample).normalize('NFKC').replace(/[ \t]/g, '');
        const findings = [
            ...PRIVACY_PATTERNS.filter(([, re]) => re.test(file.name) || re.test(sample)),
            ...contextRules.filter(([, re]) => normalized.search(re) >= 0)
        ];
        if (!findings.length) return file;
        const message = '文件可能包含敏感信息（' + [...new Set(findings.map(([name]) => name))].join('、') + '）';
        if (block) { window.alert(message + '，已阻止上传。'); return null; }
        return window.confirm(message + '，是否继续上传？') ? file : null;
    } catch {
        window.alert('本地隐私检查或打码失败，文件未上传。请重试。');
        return null;
    }
}

let pending = Promise.resolve();
export function preparePrivacyUpload(file: File) {
    const result = pending.then(() => checkUpload(file));
    pending = result.then(() => undefined, () => undefined);
    return result;
}
