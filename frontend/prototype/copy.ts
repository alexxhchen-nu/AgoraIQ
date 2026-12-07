// Reviewed copy (EN / ZH). No invented numbers: figures come from the
// demo corpus (233 turns, 3 hearings, 37 open passages, 83.9% agreement).
export type Lang = "en" | "zh";

export interface Copy {
  tabs: [string, string, string];
  job: string;
  offline: string;
  eyebrow: string;
  h1: string;
  p: string;
  cite: string;
  cta: string;
  left: string;
  ringlabel: string;
  steps: { h: string; p: string }[];
  done: string;
  next: string;
  notStarted: string;
  open: string;
  back: string;
  addh: string;
  addp: string;
  opts: { h: string; s: string }[];
  adj: {
    h: string;
    lead: string;
    quoteBy: string;
    codes: [string, string];
    exampleCodes: string;
    pick: string;
    counter: string;
  };
  twin: { h: string; lead: string; a: string; b: string; example: string };
  report: {
    h: string;
    lead: string;
    download: string;
    publish: string;
    publishNote: string;
    slide: string;
    slideDone: string;
  };
  lab: {
    h: string; lead: string;
    evalH: string; evalP: string; evalRun: string;
    ablH: string; ablP: string; ablRun: string;
    cmpH: string; cmpP: string; cmpRun: string;
    dataset: string; demoDataset: string; ticks: string;
    left: string; right: string; empty: string;
  };
  settings: {
    h: string; lead: string; modelH: string;
    offline: string; online: string;
    offlineNote: string; onlineNote: string;
    model: string; chooseModel: string;
    keyName: string; keyValue: string;
    test: string; notTested: string; testing: string; priority: string;
    readerH: string; readerP: string; readerLabel: string;
    readerLocal: string; readerNote: string;
    keysH: string; keysP: string; keySave: string;
  };
  plain: { h: string; lead: string };
  coding: { turns: string; agree: string };
  variants: string[];
  theme: [string, string];
  contrast: [string, string, string];
}

export const QUOTES = [
  "Speaking as a generalization, I think we have a long way to go. Certainly, the number of breaches that we've seen in recent years, including a very large dataset such as Equifax, suggests to me that there's a lot more work that needs to be done in general for cybersecurity and data protection.",
  "With something like a differential privacy, the devil's in the details; it has to be implemented well. But as a general principle, yes, I think it's a very positive technical development and one that is fairly recent. So we have a lot of work to do, but it shows enormous promise, in my view.",
];

export const COPY: Record<Lang, Copy> = {
  en: {
    tabs: ["Studies", "Lab", "Settings"],
    job: "Fetching hearings 62%",
    offline: "Offline model",
    eyebrow: "AI IN CONGRESS · STEP 3 OF 5",
    h1: "Decide where the two coders disagree",
    p: "The two coders read the same 233 speaker turns and disagree on 37 passages. For each one, read the quote and pick the code that fits.",
    cite: "Source: three congressional hearings from GovInfo (CHRG-115hhrg30297, CHRG-115hhrg31118, CHRG-118shrg52785). Speakers are named by role only.",
    cta: "Start deciding",
    left: "37 passages left",
    ringlabel: "steps done",
    steps: [
      {
        h: "Sources",
        p: "3 hearings and 233 speaker turns. Speakers appear by role only.",
      },
      {
        h: "Coding",
        p: "Two coders labelled every passage and agree on 83.9% of them.",
      },
      {
        h: "Adjudication",
        p: "Pick the right code for the 37 passages where the coders differ.",
      },
      {
        h: "Twin World",
        p: "Compare a change against an identical copy that stays as it is.",
      },
      {
        h: "Report",
        p: "Download the replication package or publish a read-only page.",
      },
    ],
    done: "Done",
    next: "Up next",
    notStarted: "Not started",
    open: "Open",
    back: "Back to the study",
    addh: "Add more material",
    addp: "Drop files anywhere on this page, or choose a source.",
    opts: [
      { h: "Upload files", s: "txt, pdf, docx, csv" },
      { h: "Congress hearings", s: "from GovInfo" },
      { h: "Web page", s: "public URL" },
      { h: "Built-in dataset", s: "for practice" },
    ],
    adj: {
      h: "Adjudication",
      lead: "Read the quote. Choose the code that fits, or skip it for now.",
      quoteBy: "Witness",
      codes: ["Code A", "Code B"],
      exampleCodes: "Example codes. Your codebook's codes appear here.",
      pick: "Use this code",
      counter: "passages left",
    },
    twin: {
      h: "Twin World",
      lead: "One copy gets your change. An identical copy stays as it is. The difference between them is what your change did.",
      a: "With your change",
      b: "Unchanged copy",
      example: "Example values, not results from this study.",
    },
    report: {
      h: "Report",
      lead: "Share what you found. The package holds the data, the codes and the steps, so others can repeat the study.",
      download: "Download replication package",
      publish: "Publish a read-only page",
      publishNote: "Anyone with the link can read it. Nobody can edit it.",
      slide: "Slide to publish",
      slideDone: "Published",
    },
    plain: { h: "Add material", lead: "Choose how to bring your material in." },
    coding: { turns: "speaker turns", agree: "agreement" },
    lab: {
      h: "Lab",
      lead: "Advanced tools for evaluating and comparing runs. They sit outside the five study steps.",
      evalH: "Coding evaluation",
      evalP: "Check the coders against a dataset. Runs offline.",
      evalRun: "Run offline evaluation",
      ablH: "Ablation study",
      ablP: "Compares grounded and ungrounded agents across seeds and models, with 95% confidence intervals.",
      ablRun: "Run multi-seed ablation",
      cmpH: "Scenario comparison",
      cmpP: "Run two dynamics models on the same data and compare them side by side.",
      cmpRun: "Compare scenarios",
      dataset: "Dataset",
      demoDataset: "AI hearings (demo)",
      ticks: "Ticks",
      left: "Left dynamics",
      right: "Right dynamics",
      empty: "No result yet. Run it and the result appears here.",
    },
    settings: {
      h: "Settings",
      lead: "How AgoraIQ reaches a language model, reads web pages and stores keys.",
      modelH: "Model connection",
      offline: "Offline model",
      online: "Online model",
      offlineNote: "Deterministic and reproducible. Nothing leaves this computer.",
      onlineNote: "Sends passages to the model you choose. Results can vary between runs.",
      model: "Model",
      chooseModel: "Choose a model",
      keyName: "Key name",
      keyValue: "Key value",
      test: "Test connection",
      notTested: "Not tested yet.",
      testing: "Prototype only: the test is not connected.",
      priority: "Values set here win over environment variables. Environment variables only supply the defaults.",
      readerH: "Page reader",
      readerP: "The service that turns a web page into text.",
      readerLabel: "Reader",
      readerLocal: "Local (stays on this computer)",
      readerNote: "This reader is a third-party service. It receives the page address and its terms of use apply. Choose Local to keep everything on this computer.",
      keysH: "Saved keys",
      keysP: "Keys are stored on this computer only.",
      keySave: "Save key",
    },
    variants: ["Cards", "Rail", "Focus"],
    theme: ["Light", "Dark"],
    contrast: ["Standard", "Medium", "High"],
  },
  zh: {
    tabs: ["研究", "实验室", "设置"],
    job: "正在获取听证会 62%",
    offline: "离线模型",
    eyebrow: "AI 与国会 · 第 3 步，共 5 步",
    h1: "处理两位编码员的分歧",
    p: "两位编码员读了同样的 233 段发言，在 37 处意见不一致。请逐条阅读引文，选出合适的编码。",
    cite: "来源：GovInfo 上的三场国会听证会（CHRG-115hhrg30297、CHRG-115hhrg31118、CHRG-118shrg52785）。发言人只按角色命名。",
    cta: "开始裁定",
    left: "还剩 37 处",
    ringlabel: "已完成",
    steps: [
      { h: "资料来源", p: "3 场听证会，233 段发言。发言人只显示角色。" },
      { h: "编码", p: "两位编码员给每个段落打了标签，一致率 83.9%。" },
      { h: "裁定", p: "37 处编码不一致，请你来选。" },
      { h: "平行世界", p: "把一项改变和一份保持原样的副本放在一起比较。" },
      { h: "报告", p: "下载复现包，或发布只读页面。" },
    ],
    done: "已完成",
    next: "下一步",
    notStarted: "未开始",
    open: "打开",
    back: "返回研究",
    addh: "添加更多资料",
    addp: "把文件拖到页面任意位置，或选择一个来源。",
    opts: [
      { h: "上传文件", s: "txt、pdf、docx、csv" },
      { h: "国会听证会", s: "来自 GovInfo" },
      { h: "网页", s: "公开网址" },
      { h: "内置数据集", s: "用于练习" },
    ],
    adj: {
      h: "裁定",
      lead: "阅读引文，选出合适的编码，也可以先跳过。",
      quoteBy: "证人",
      codes: ["编码 A", "编码 B"],
      exampleCodes: "示例编码。这里会显示你的编码手册中的编码。",
      pick: "使用这个编码",
      counter: "处待裁定",
    },
    twin: {
      h: "平行世界",
      lead: "一份副本应用你的改变，另一份完全相同的副本保持原样。两者的差别就是这项改变的作用。",
      a: "应用改变",
      b: "保持原样",
      example: "示例数值，不是本研究的结果。",
    },
    report: {
      h: "报告",
      lead: "分享你的发现。复现包包含数据、编码和步骤，别人可以重复这项研究。",
      download: "下载复现包",
      publish: "发布只读页面",
      publishNote: "任何拿到链接的人都能阅读，但不能修改。",
      slide: "滑动以发布",
      slideDone: "已发布",
    },
    plain: { h: "添加资料", lead: "选择导入资料的方式。" },
    coding: { turns: "段发言", agree: "一致率" },
    lab: {
      h: "实验室",
      lead: "用于评估和比较运行结果的进阶工具，不属于研究的五个步骤。",
      evalH: "编码评估",
      evalP: "用数据集检验编码员的结果，离线运行。",
      evalRun: "运行离线评估",
      ablH: "消融研究",
      ablP: "在多个随机种子和模型上比较有锚定与无锚定的智能体，给出 95% 置信区间。",
      ablRun: "运行多种子消融",
      cmpH: "场景对比",
      cmpP: "用同一份数据运行两种动力学模型，并排比较。",
      cmpRun: "对比场景",
      dataset: "数据集",
      demoDataset: "AI 听证会（演示）",
      ticks: "推演步数",
      left: "左侧动力学",
      right: "右侧动力学",
      empty: "还没有结果。运行后，结果会显示在这里。",
    },
    settings: {
      h: "设置",
      lead: "设置 AgoraIQ 如何连接语言模型、读取网页和保存密钥。",
      modelH: "模型连接",
      offline: "离线模型",
      online: "在线模型",
      offlineNote: "结果确定、可复现，数据不会离开这台电脑。",
      onlineNote: "会把段落发送给你选择的模型，每次运行的结果可能不同。",
      model: "模型",
      chooseModel: "选择模型",
      keyName: "密钥名称",
      keyValue: "密钥内容",
      test: "测试连接",
      notTested: "尚未测试。",
      testing: "仅为原型：测试尚未接通。",
      priority: "在这里设置的值优先于环境变量，环境变量只提供默认值。",
      readerH: "网页阅读器",
      readerP: "把网页转换成文字的服务。",
      readerLabel: "阅读器",
      readerLocal: "本地（数据留在这台电脑）",
      readerNote: "这是第三方服务，会收到网页地址，并适用它的使用条款。选择“本地”可让一切留在这台电脑上。",
      keysH: "已保存的密钥",
      keysP: "密钥只保存在这台电脑上。",
      keySave: "保存密钥",
    },
    variants: ["卡片", "侧栏", "聚焦"],
    theme: ["浅色", "深色"],
    contrast: ["标准", "中等", "高"],
  },
};
