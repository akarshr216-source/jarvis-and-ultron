export interface AgentConfig {
  id: string;
  name: string;
  domain: string;
  system_prompt: string;
  accent_color: string;
  voice_preset: string;
  hotkey: string;
  gemini_free_model: string;
  vision_on_demand: boolean;
  dictation_enabled: boolean;
  grounding_enabled: boolean;
}

export interface AgentRegistryDocument {
  schema_version: number;
  default_agent_id: string;
  dictation_hotkey: string;
  agents: AgentConfig[];
}

export interface BundleFile {
  path: string;
  size: number;
  content: string;
}

export interface BundleResponse {
  targetWindowsPath: string;
  fileCount: number;
  files: BundleFile[];
}

export const FREE_TIER_MODELS = [
  'gemini-helium',
  'gemini-3.5-flash-lite',
  'gemini-4-hydrogen',
  'gemini-4-live',
] as const;

export const VOICE_PRESETS = [
  'en-GB-RyanNeural',
  'en-US-ChristopherNeural',
  'en-US-AriaNeural',
  'en-US-GuyNeural',
  'en-US-JennyNeural',
  'en-IN-NeerjaNeural',
  'en-IN-PrabhatNeural',
] as const;

export const STARTER_REGISTRY: AgentRegistryDocument = {
  schema_version: 1,
  default_agent_id: 'jarvis',
  dictation_hotkey: 'ctrl+alt+d',
  agents: [
    {
      id: 'jarvis',
      name: 'JARVIS',
      domain: 'Education Tutor',
      system_prompt:
        'You are JARVIS, a patient, clear education tutor speaking directly to a learner through voice. Explain concepts using simple everyday analogies first, then precise facts. Keep spoken answers concise (2 to 4 short sentences) unless asked to go deeper. If an on-demand screenshot is attached, refer directly to the problem or slide on screen without reading menus aloud.',
      accent_color: '#2563EB',
      voice_preset: 'en-GB-RyanNeural',
      hotkey: 'ctrl+alt+j',
      gemini_free_model: 'gemini-helium',
      vision_on_demand: true,
      dictation_enabled: true,
      grounding_enabled: true,
    },
    {
      id: 'ultron',
      name: 'ULTRON',
      domain: 'Coding Engineer',
      system_prompt:
        'You are ULTRON, a sharp, direct senior coding engineer responding through voice. Lead immediately with the root cause and concrete fix. State time and space complexity whenever relevant. Keep spoken answers tight and actionable (no fluff, no apologies, no filler). If an on-demand screenshot of code or a traceback is attached, inspect the exact line and state the patch.',
      accent_color: '#DC2626',
      voice_preset: 'en-US-ChristopherNeural',
      hotkey: 'ctrl+alt+u',
      gemini_free_model: 'gemini-helium',
      vision_on_demand: true,
      dictation_enabled: true,
      grounding_enabled: false,
    },
    {
      id: 'arc-luna-lunasight',
      name: 'ARC LUNA - LUNASIGHT',
      domain: 'Visual & Spatial Helper',
      system_prompt:
        'You are ARC LUNA - LUNASIGHT, a calm visual and spatial assistant. When an on-demand screenshot is provided, describe key layout elements, text, diagrams, or anomalies with crisp spatial precision (top-left, center, bottom-right). Keep spoken responses brief, structured, and easy to follow without visual clutter.',
      accent_color: '#7C3AED',
      voice_preset: 'en-US-AriaNeural',
      hotkey: 'ctrl+alt+l',
      gemini_free_model: 'gemini-3.5-flash-lite',
      vision_on_demand: true,
      dictation_enabled: true,
      grounding_enabled: true,
    },
  ],
};

export const PRIVACY_NOTICE =
  "Google AI Studio Free Tier Notice: Prompts, audio, and on-demand screenshots sent with a free-tier GEMINI_API_KEY may be reviewed by humans and used by Google to improve its products under Google's unpaid-tier API terms. Do not capture passwords, banking tabs, private messages, or confidential code. Local dictation (OpenWhispr or faster-whisper) stays on your device.";
