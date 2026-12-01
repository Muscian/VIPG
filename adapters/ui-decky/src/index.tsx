import { callable, definePlugin } from "@decky/api";
import {
  ButtonItem,
  DialogCheckbox,
  DropdownItem,
  PanelSection,
  PanelSectionRow,
  SliderField,
  TextField,
} from "@decky/ui";
import { useCallback, useEffect, useRef, useState } from "react";

type Rect = { x: number; y: number; width: number; height: number };
type Zone = {
  region: Rect;
  contrast: number;
  saturation: number;
  invert: boolean;
};
type Visual = {
  enabled: boolean;
  zones: Zone[];
  color: string;
  magnifier: { enabled: boolean; zoom: number };
};
type State = {
  key: string;
  default_visual?: Visual;
  library?: { id: string; name: string }[];
  carousel?: string[];
  active_saved?: string | null;
  profile: {
    visual: Visual;
    reader: { continuous: boolean; rate: number; language: string; roi: Rect };
  };
};
type Body = Record<string, unknown>;
const call = callable<
  [string, string, Body | null],
  State | { error: string } | { status: string; text?: string }
>("request");
type SetupStatus = {
  available: boolean;
  installing?: boolean;
  current?: boolean;
  error?: string;
  launch_options?: string;
};
const setupStatus = callable<[], SetupStatus>("setup_status");
const installRuntime = callable<[], void>("install_runtime");

const options = (labels: Record<string, string>) =>
  Object.entries(labels).map(([data, label]) => ({ data, label }));

function Rectangle({
  region,
  change,
}: {
  region: Rect;
  change: (r: Rect) => void;
}) {
  const labels = {
    x: "Left",
    y: "Top",
    width: "Width",
    height: "Height",
  };
  return (
    <>
      {(Object.keys(labels) as (keyof Rect)[]).map((key) => {
        const position = key === "x" || key === "y";
        const max = {
          x: 1 - region.width,
          y: 1 - region.height,
          width: 1 - region.x,
          height: 1 - region.y,
        }[key];
        return (
          <PanelSectionRow key={key}>
            <SliderField
              label={labels[key]}
              value={Math.round(region[key] * 100)}
              min={position ? 0 : 1}
              max={Math.round(max * 100)}
              step={1}
              showValue
              valueSuffix="%"
              onChange={(value) =>
                change({ ...region, [key]: Math.min(value / 100, max) })
              }
            />
          </PanelSectionRow>
        );
      })}
    </>
  );
}

function Panel() {
  const [state, setState] = useState<State>();
  const [setup, setSetup] = useState<SetupStatus>();
  const [showGuide, setShowGuide] = useState(false);
  const [testingVoice, setTestingVoice] = useState(false);
  const [notice, setNotice] = useState("");
  const [reading, setReading] = useState(false);
  const [target, setTarget] = useState("zone");
  const [profileName, setProfileName] = useState("");
  const [savedId, setSavedId] = useState("");
  const alive = useRef(true);
  const writes = useRef(Promise.resolve());
  const count = useRef(0);
  const revision = useRef(0);
  const refreshing = useRef(false);
  const refresh = useCallback(async () => {
    if (refreshing.current) return;
    refreshing.current = true;
    const rev = revision.current;
    try {
      const status = await setupStatus();
      if (!alive.current) return;
      setSetup(status);
      if (status.installing || (status.available && !status.current)) return;
      const data = await call("GET", "/v1/state", null);
      if (!alive.current || rev !== revision.current || count.current) return;
      if ("error" in data) {
        setState(undefined);
        setNotice(data.error);
      } else if ("profile" in data) {
        setState(data);
      }
    } catch (error) {
      if (alive.current) setNotice(String(error));
    } finally {
      refreshing.current = false;
    }
  }, []);
  useEffect(() => {
    alive.current = true;
    void refresh();
    const timer = setInterval(() => {
      if (!count.current) void refresh();
    }, 1200);
    return () => {
      alive.current = false;
      clearInterval(timer);
    };
  }, [refresh]);
  useEffect(() => {
    setSavedId("");
    setProfileName("");
  }, [state?.key]);

  function save(method: string, path: string, data: Body, onSuccess?: () => void) {
    count.current++;
    revision.current++;
    writes.current = writes.current.then(async () => {
      try {
        const result = await call(method, path, data);
        if (!alive.current) return;
        if ("error" in result) setNotice(result.error);
        else if ("profile" in result) {
          setState(result);
          setNotice("");
          onSuccess?.();
        }
      } catch (err) {
        if (alive.current) setNotice(String(err));
      } finally {
        count.current--;
      }
    });
  }
  async function read(full: boolean) {
    setReading(true);
    try {
      const result = await call("POST", "/v1/read", { full });
      if (alive.current)
        setNotice(
          "error" in result
            ? result.error
            : ("text" in result && result.text) || "No text detected",
        );
    } catch (err) {
      if (alive.current) setNotice(String(err));
    } finally {
      if (alive.current) setReading(false);
    }
  }
  async function install() {
    setNotice("");
    setSetup({ available: true, installing: true });
    try {
      await installRuntime();
      await refresh();
    } catch (error) {
      setNotice(String(error));
      setSetup({ available: true });
    }
  }

  async function testVoice() {
    setTestingVoice(true);
    try {
      const result = await call("POST", "/v1/speak", {
        text: "VisionDeck is ready. This is the test voice.",
      });
      setNotice("error" in result ? result.error : "Voice test queued.");
    } catch (error) {
      setNotice(String(error));
    } finally {
      setTestingVoice(false);
    }
  }

  if (!state || setup?.installing || (setup?.available && !setup.current)) {
    return (
      <div
        style={{
          background: "#101820",
          color: "#fff",
          fontSize: "20px",
          lineHeight: 1.4,
        }}
      >
        <PanelSection title="Set up VisionDeck">
          <PanelSectionRow>
            <p role="status">
              {setup?.installing
                ? "Setting up the reader, speech models, and filters. This may take a few minutes."
                : setup?.error ||
                  notice ||
                  (setup?.available
                    ? "Connect your Steam Deck to the internet to set up the reader, speech models, and filters."
                    : "Connecting to the service…")}
            </p>
          </PanelSectionRow>
          {setup?.available && !setup.installing && (
            <PanelSectionRow>
              <ButtonItem onClick={() => void install()}>
                {setup.error || notice
                  ? "Retry setup"
                  : "Set up VisionDeck"}
              </ButtonItem>
            </PanelSectionRow>
          )}
        </PanelSection>
      </div>
    );
  }
  const { reader } = state.profile;
  const visual = state.default_visual ?? state.profile.visual;
  const savedOptions = (state.library ?? []).map(({ id, name }) => ({ data: id, label: name }));
  const selected = savedOptions.find(({ data }) => data === savedId);
  const active = savedOptions.find(({ data }) => data === state.active_saved);
  const patch = (data: Body) =>
    save("PATCH", "/v1/profile", { key: state.key, patch: data });
  const zone = visual.zones[0] || {
    region: reader.roi,
    contrast: 1.4,
    saturation: 1,
    invert: false,
  };
  return (
    <div
      style={{
        background: "#101820",
        color: "#fff",
        fontSize: "20px",
        lineHeight: 1.4,
      }}
    >
      <PanelSection title="Screen reader">
        <PanelSectionRow>
          <ButtonItem disabled={testingVoice} onClick={() => void testVoice()}>
            Test voice
          </ButtonItem>
        </PanelSectionRow>
        <p>Profile {state.key}</p>
        <PanelSectionRow>
          <ButtonItem disabled={reading} onClick={() => void read(false)}>
            {reading ? "Reading…" : "Read region now"}
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem disabled={reading} onClick={() => void read(true)}>
            Read full screen
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <DialogCheckbox
            label="Read subtitles automatically"
            checked={reader.continuous}
            controlled
            onChange={(continuous) => patch({ reader: { continuous } })}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <DropdownItem
            label="Voice language"
            rgOptions={options({ es: "Spanish", en: "English" })}
            selectedOption={reader.language}
            onChange={(o) => patch({ reader: { language: o.data } })}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <SliderField
            label="Speech rate"
            min={0.5}
            max={2}
            step={0.1}
            value={reader.rate}
            showValue
            onChange={(rate) => patch({ reader: { rate } })}
          />
        </PanelSectionRow>
        {notice && <p role="status">{notice}</p>}
      </PanelSection>
      <PanelSection title="Visual filters">
        {setup?.launch_options && (
          <PanelSectionRow>
            <ButtonItem onClick={() => setShowGuide(!showGuide)}>
              {showGuide
                ? "Hide instructions"
                : "Enable filters for a game"}
            </ButtonItem>
          </PanelSectionRow>
        )}
        {showGuide && (
          <PanelSectionRow>
            <div>
              <p>
                Open the game's properties in your Steam library. Under General, add this line to Launch Options.
              </p>
              <p style={{ overflowWrap: "anywhere" }}>
                {setup?.launch_options}
              </p>
            </div>
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <DialogCheckbox
            label="Enable filters"
            checked={visual.enabled}
            controlled
            onChange={(enabled) => patch({ visual: { enabled } })}
          />
        </PanelSectionRow>
        {state.library && (
          <PanelSectionRow>
            <p>Hold L4 + L5 + R4 + R5 in the game to edit regional filters.</p>
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <DropdownItem
            label="Color vision correction"
            rgOptions={options({
              none: "Off",
              protanopia: "Protanopia",
              deuteranopia: "Deuteranopia",
              tritanopia: "Tritanopia",
            })}
            selectedOption={visual.color}
            onChange={(o) => patch({ visual: { color: o.data } })}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <DialogCheckbox
            label="Enable magnifier"
            checked={visual.magnifier.enabled}
            controlled
            onChange={(enabled) =>
              patch({ visual: { magnifier: { enabled } } })
            }
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <SliderField
            label="Magnifier zoom"
            min={1}
            max={6}
            step={0.1}
            value={visual.magnifier.zoom}
            showValue
            valueSuffix="×"
            onChange={(zoom) => patch({ visual: { magnifier: { zoom } } })}
          />
        </PanelSectionRow>
      </PanelSection>
      {state.library && (
        <PanelSection title="Saved profiles">
          <PanelSectionRow><p>Active profile · {active?.label ?? "Game default"}</p></PanelSectionRow>
          <PanelSectionRow>
            <TextField
              label="Profile name"
              value={profileName}
              onChange={(event) => setProfileName(event.target.value.slice(0, 48))}
            />
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem onClick={() => save("POST", "/v1/save-profile", {
              key: state.key,
              name: profileName.trim() || null,
            }, () => setProfileName(""))}>
              Save current visual profile
            </ButtonItem>
          </PanelSectionRow>
          {!!savedOptions.length && (
            <PanelSectionRow>
              <DropdownItem
                label="Saved profile"
                rgOptions={savedOptions}
                selectedOption={savedId}
                strDefaultLabel="Select"
                onChange={(o) => setSavedId(o.data)}
              />
            </PanelSectionRow>
          )}
          {selected && (
            <>
              <PanelSectionRow>
                <DialogCheckbox
                  label="Include in this game's carousel"
                  checked={state.carousel?.includes(savedId) ?? false}
                  controlled
                  onChange={(included) => save("POST", "/v1/carousel", {
                    key: state.key,
                    id: savedId,
                    included,
                  })}
                />
              </PanelSectionRow>
              <PanelSectionRow>
                <ButtonItem onClick={() => save("POST", "/v1/load-profile", {
                  key: state.key,
                  id: savedId,
                })}>
                  Load as game default
                </ButtonItem>
              </PanelSectionRow>
            </>
          )}
        </PanelSection>
      )}
      <PanelSection title="Screen regions">
        <PanelSectionRow>
          <DropdownItem
            label="Edit region"
            rgOptions={options({
              zone: "Dynamic zone 1",
              reader: "Subtitles (OCR)",
            })}
            selectedOption={target}
            onChange={(o) => setTarget(o.data)}
          />
        </PanelSectionRow>
        <Rectangle
          region={target === "reader" ? reader.roi : zone.region}
          change={(region) =>
            patch(
              target === "reader"
                ? { reader: { roi: region } }
                : {
                    visual: {
                      zones: [{ ...zone, region }, ...visual.zones.slice(1)],
                    },
                  },
            )
          }
        />
      </PanelSection>
    </div>
  );
}
export default definePlugin(() => ({
  name: "VisionDeck",
  titleView: <strong>VisionDeck</strong>,
  content: <Panel />,
  icon: <span aria-label="VisionDeck">◉</span>,
}));
