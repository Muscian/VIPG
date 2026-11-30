import { callable, definePlugin } from "@decky/api";
import {
  ButtonItem,
  DropdownItem,
  PanelSection,
  PanelSectionRow,
  SliderField,
  ToggleField,
} from "@decky/ui";
import { useCallback, useEffect, useRef, useState } from "react";

type Rect = { x: number; y: number; width: number; height: number };
type Zone = {
  region: Rect;
  contrast: number;
  saturation: number;
  invert: boolean;
};
type State = {
  key: string;
  profile: {
    visual: {
      enabled: boolean;
      zones: Zone[];
      color: string;
      magnifier: { enabled: boolean; zoom: number };
    };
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

const presets: Record<string, string> = {
  contrast: "Alto contraste",
  magnifier: "Lupa de subtítulos",
  edges: "Realce de bordes",
  color: "Daltonismo",
};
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
    x: "Izquierda",
    y: "Arriba",
    width: "Ancho",
    height: "Alto",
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
  const [preset, setPreset] = useState("");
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
    setPreset("");
  }, [state?.key]);

  function save(method: string, path: string, data: Body) {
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
            : ("text" in result && result.text) || "Sin texto detectado",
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
        text: "VisionDeck está listo. Estás escuchando la voz de prueba.",
      });
      setNotice("error" in result ? result.error : "Prueba de voz enviada.");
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
        <PanelSection title="Configurar VisionDeck">
          <PanelSectionRow>
            <p role="status">
              {setup?.installing
                ? "Preparando el lector, las voces y los filtros. Puede tardar unos minutos."
                : setup?.error ||
                  notice ||
                  (setup?.available
                    ? "Conectá la Steam Deck a internet para preparar el lector, las voces y los filtros."
                    : "Conectando con el servicio…")}
            </p>
          </PanelSectionRow>
          {setup?.available && !setup.installing && (
            <PanelSectionRow>
              <ButtonItem onClick={() => void install()}>
                {setup.error || notice
                  ? "Reintentar instalación"
                  : "Preparar VisionDeck"}
              </ButtonItem>
            </PanelSectionRow>
          )}
        </PanelSection>
      </div>
    );
  }
  const { visual, reader } = state.profile;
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
      <PanelSection title="Lectura de pantalla">
        <PanelSectionRow>
          <ButtonItem disabled={testingVoice} onClick={() => void testVoice()}>
            Probar voz
          </ButtonItem>
        </PanelSectionRow>
        <p>Perfil {state.key}</p>
        <PanelSectionRow>
          <ButtonItem disabled={reading} onClick={() => void read(false)}>
            {reading ? "Leyendo…" : "Leer región ahora"}
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem disabled={reading} onClick={() => void read(true)}>
            Leer pantalla completa
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ToggleField
            label="Leer subtítulos automáticamente"
            checked={reader.continuous}
            onChange={(continuous) => patch({ reader: { continuous } })}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <DropdownItem
            label="Idioma de voz"
            rgOptions={options({ es: "Español", en: "Inglés" })}
            selectedOption={reader.language}
            onChange={(o) => patch({ reader: { language: o.data } })}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <SliderField
            label="Velocidad de voz"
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
      <PanelSection title="Filtros visuales">
        {setup?.launch_options && (
          <PanelSectionRow>
            <ButtonItem onClick={() => setShowGuide(!showGuide)}>
              {showGuide
                ? "Ocultar instrucciones"
                : "Activar filtros en un juego"}
            </ButtonItem>
          </PanelSectionRow>
        )}
        {showGuide && (
          <PanelSectionRow>
            <div>
              <p>
                En la biblioteca de Steam, abrí las propiedades del juego. En
                General, agregá esta línea a Opciones de lanzamiento.
              </p>
              <p style={{ overflowWrap: "anywhere" }}>
                {setup?.launch_options}
              </p>
            </div>
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <ToggleField
            label="Activar filtros"
            checked={visual.enabled}
            onChange={(enabled) => patch({ visual: { enabled } })}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <DropdownItem
            label="Aplicar preset"
            rgOptions={options(presets)}
            selectedOption={preset}
            strDefaultLabel="Seleccionar"
            onChange={(o) => {
              setPreset(o.data);
              save("POST", "/v1/preset", { key: state.key, name: o.data });
            }}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <DropdownItem
            label="Corrección de color"
            rgOptions={options({
              none: "Desactivada",
              protanopia: "Protanopía",
              deuteranopia: "Deuteranopía",
              tritanopia: "Tritanopía",
            })}
            selectedOption={visual.color}
            onChange={(o) => patch({ visual: { color: o.data } })}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ToggleField
            label="Activar lupa"
            checked={visual.magnifier.enabled}
            onChange={(enabled) =>
              patch({ visual: { magnifier: { enabled } } })
            }
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <SliderField
            label="Aumento de lupa"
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
      <PanelSection title="Regiones de pantalla">
        <PanelSectionRow>
          <DropdownItem
            label="Editar región"
            rgOptions={options({
              zone: "Zona dinámica 1",
              reader: "Subtítulos (OCR)",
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
