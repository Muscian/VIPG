const manifest = {"name":"VisionDeck"};
const API_VERSION = 2;
const internalAPIConnection = window.__DECKY_SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED_deckyLoaderAPIInit;
if (!internalAPIConnection) {
    throw new Error('[@decky/api]: Failed to connect to the loader as as the loader API was not initialized. This is likely a bug in Decky Loader.');
}
let api;
try {
    api = internalAPIConnection.connect(API_VERSION, manifest.name);
}
catch {
    api = internalAPIConnection.connect(1, manifest.name);
    console.warn(`[@decky/api] Requested API version ${API_VERSION} but the running loader only supports version 1. Some features may not work.`);
}
if (api._version != API_VERSION) {
    console.warn(`[@decky/api] Requested API version ${API_VERSION} but the running loader only supports version ${api._version}. Some features may not work.`);
}
const callable = api.callable;
const definePlugin = (fn) => {
    return (...args) => {
        return fn(...args);
    };
};

const call = callable("request");
const setupStatus = callable("setup_status");
const installRuntime = callable("install_runtime");
const options = (labels) => Object.entries(labels).map(([data, label]) => ({ data, label }));
function Rectangle({ region, change, }) {
    const labels = {
        x: "Left",
        y: "Top",
        width: "Width",
        height: "Height",
    };
    return (SP_JSX.jsx(SP_JSX.Fragment, { children: Object.keys(labels).map((key) => {
            const position = key === "x" || key === "y";
            const max = {
                x: 1 - region.width,
                y: 1 - region.height,
                width: 1 - region.x,
                height: 1 - region.y,
            }[key];
            return (SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.SliderField, { label: labels[key], value: Math.round(region[key] * 100), min: position ? 0 : 1, max: Math.round(max * 100), step: 1, showValue: true, valueSuffix: "%", onChange: (value) => change({ ...region, [key]: Math.min(value / 100, max) }) }) }, key));
        }) }));
}
function Panel() {
    const [state, setState] = SP_REACT.useState();
    const [setup, setSetup] = SP_REACT.useState();
    const [showGuide, setShowGuide] = SP_REACT.useState(false);
    const [testingVoice, setTestingVoice] = SP_REACT.useState(false);
    const [notice, setNotice] = SP_REACT.useState("");
    const [reading, setReading] = SP_REACT.useState(false);
    const [target, setTarget] = SP_REACT.useState("zone");
    const [profileName, setProfileName] = SP_REACT.useState("");
    const [savedId, setSavedId] = SP_REACT.useState("");
    const alive = SP_REACT.useRef(true);
    const writes = SP_REACT.useRef(Promise.resolve());
    const count = SP_REACT.useRef(0);
    const revision = SP_REACT.useRef(0);
    const refreshing = SP_REACT.useRef(false);
    const refresh = SP_REACT.useCallback(async () => {
        if (refreshing.current)
            return;
        refreshing.current = true;
        const rev = revision.current;
        try {
            const status = await setupStatus();
            if (!alive.current)
                return;
            setSetup(status);
            if (status.installing || (status.available && !status.current))
                return;
            const data = await call("GET", "/v1/state", null);
            if (!alive.current || rev !== revision.current || count.current)
                return;
            if ("error" in data) {
                setState(undefined);
                setNotice(data.error);
            }
            else if ("profile" in data) {
                setState(data);
            }
        }
        catch (error) {
            if (alive.current)
                setNotice(String(error));
        }
        finally {
            refreshing.current = false;
        }
    }, []);
    SP_REACT.useEffect(() => {
        alive.current = true;
        void refresh();
        const timer = setInterval(() => {
            if (!count.current)
                void refresh();
        }, 1200);
        return () => {
            alive.current = false;
            clearInterval(timer);
        };
    }, [refresh]);
    SP_REACT.useEffect(() => {
        setSavedId("");
        setProfileName("");
    }, [state?.key]);
    function save(method, path, data, onSuccess) {
        count.current++;
        revision.current++;
        writes.current = writes.current.then(async () => {
            try {
                const result = await call(method, path, data);
                if (!alive.current)
                    return;
                if ("error" in result)
                    setNotice(result.error);
                else if ("profile" in result) {
                    setState(result);
                    setNotice("");
                    onSuccess?.();
                }
            }
            catch (err) {
                if (alive.current)
                    setNotice(String(err));
            }
            finally {
                count.current--;
            }
        });
    }
    async function read(full) {
        setReading(true);
        try {
            const result = await call("POST", "/v1/read", { full });
            if (alive.current)
                setNotice("error" in result
                    ? result.error
                    : ("text" in result && result.text) || "No text detected");
        }
        catch (err) {
            if (alive.current)
                setNotice(String(err));
        }
        finally {
            if (alive.current)
                setReading(false);
        }
    }
    async function install() {
        setNotice("");
        setSetup({ available: true, installing: true });
        try {
            await installRuntime();
            await refresh();
        }
        catch (error) {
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
        }
        catch (error) {
            setNotice(String(error));
        }
        finally {
            setTestingVoice(false);
        }
    }
    if (!state || setup?.installing || (setup?.available && !setup.current)) {
        return (SP_JSX.jsx("div", { style: {
                background: "#101820",
                color: "#fff",
                fontSize: "20px",
                lineHeight: 1.4,
            }, children: SP_JSX.jsxs(DFL.PanelSection, { title: "Set up VisionDeck", children: [SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx("p", { role: "status", children: setup?.installing
                                ? "Setting up the reader, speech models, and filters. This may take a few minutes."
                                : setup?.error ||
                                    notice ||
                                    (setup?.available
                                        ? "Connect your Steam Deck to the internet to set up the reader, speech models, and filters."
                                        : "Connecting to the service…") }) }), setup?.available && !setup.installing && (SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { onClick: () => void install(), children: setup.error || notice
                                ? "Retry setup"
                                : "Set up VisionDeck" }) }))] }) }));
    }
    const { reader } = state.profile;
    const visual = state.default_visual ?? state.profile.visual;
    const savedOptions = (state.library ?? []).map(({ id, name }) => ({ data: id, label: name }));
    const selected = savedOptions.find(({ data }) => data === savedId);
    const active = savedOptions.find(({ data }) => data === state.active_saved);
    const patch = (data) => save("PATCH", "/v1/profile", { key: state.key, patch: data });
    const zone = visual.zones[0] || {
        region: reader.roi,
        contrast: 1.4,
        saturation: 1,
        invert: false,
    };
    return (SP_JSX.jsxs("div", { style: {
            background: "#101820",
            color: "#fff",
            fontSize: "20px",
            lineHeight: 1.4,
        }, children: [SP_JSX.jsxs(DFL.PanelSection, { title: "Screen reader", children: [SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { disabled: testingVoice, onClick: () => void testVoice(), children: "Test voice" }) }), SP_JSX.jsxs("p", { children: ["Profile ", state.key] }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { disabled: reading, onClick: () => void read(false), children: reading ? "Reading…" : "Read region now" }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { disabled: reading, onClick: () => void read(true), children: "Read full screen" }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.DialogCheckbox, { label: "Read subtitles automatically", checked: reader.continuous, controlled: true, onChange: (continuous) => patch({ reader: { continuous } }) }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.DropdownItem, { label: "Voice language", rgOptions: options({ es: "Spanish", en: "English" }), selectedOption: reader.language, onChange: (o) => patch({ reader: { language: o.data } }) }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.SliderField, { label: "Speech rate", min: 0.5, max: 2, step: 0.1, value: reader.rate, showValue: true, onChange: (rate) => patch({ reader: { rate } }) }) }), notice && SP_JSX.jsx("p", { role: "status", children: notice })] }), SP_JSX.jsxs(DFL.PanelSection, { title: "Visual filters", children: [setup?.launch_options && (SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { onClick: () => setShowGuide(!showGuide), children: showGuide
                                ? "Hide instructions"
                                : "Enable filters for a game" }) })), showGuide && (SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsxs("div", { children: [SP_JSX.jsx("p", { children: "Open the game's properties in your Steam library. Under General, add this line to Launch Options." }), SP_JSX.jsx("p", { style: { overflowWrap: "anywhere" }, children: setup?.launch_options })] }) })), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.DialogCheckbox, { label: "Enable filters", checked: visual.enabled, controlled: true, onChange: (enabled) => patch({ visual: { enabled } }) }) }), state.library && (SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx("p", { children: "Hold L4 + L5 + R4 + R5 in the game to edit regional filters." }) })), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.DropdownItem, { label: "Color vision correction", rgOptions: options({
                                none: "Off",
                                protanopia: "Protanopia",
                                deuteranopia: "Deuteranopia",
                                tritanopia: "Tritanopia",
                            }), selectedOption: visual.color, onChange: (o) => patch({ visual: { color: o.data } }) }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.DialogCheckbox, { label: "Enable magnifier", checked: visual.magnifier.enabled, controlled: true, onChange: (enabled) => patch({ visual: { magnifier: { enabled } } }) }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.SliderField, { label: "Magnifier zoom", min: 1, max: 6, step: 0.1, value: visual.magnifier.zoom, showValue: true, valueSuffix: "\u00D7", onChange: (zoom) => patch({ visual: { magnifier: { zoom } } }) }) })] }), state.library && (SP_JSX.jsxs(DFL.PanelSection, { title: "Saved profiles", children: [SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsxs("p", { children: ["Active profile \u00B7 ", active?.label ?? "Game default"] }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.TextField, { label: "Profile name", value: profileName, onChange: (event) => setProfileName(event.target.value.slice(0, 48)) }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { onClick: () => save("POST", "/v1/save-profile", {
                                key: state.key,
                                name: profileName.trim() || null,
                            }, () => setProfileName("")), children: "Save current visual profile" }) }), !!savedOptions.length && (SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.DropdownItem, { label: "Saved profile", rgOptions: savedOptions, selectedOption: savedId, strDefaultLabel: "Select", onChange: (o) => setSavedId(o.data) }) })), selected && (SP_JSX.jsxs(SP_JSX.Fragment, { children: [SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.DialogCheckbox, { label: "Include in this game's carousel", checked: state.carousel?.includes(savedId) ?? false, controlled: true, onChange: (included) => save("POST", "/v1/carousel", {
                                        key: state.key,
                                        id: savedId,
                                        included,
                                    }) }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { onClick: () => save("POST", "/v1/load-profile", {
                                        key: state.key,
                                        id: savedId,
                                    }), children: "Load as game default" }) })] }))] })), SP_JSX.jsxs(DFL.PanelSection, { title: "Screen regions", children: [SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.DropdownItem, { label: "Edit region", rgOptions: options({
                                zone: "Dynamic zone 1",
                                reader: "Subtitles (OCR)",
                            }), selectedOption: target, onChange: (o) => setTarget(o.data) }) }), SP_JSX.jsx(Rectangle, { region: target === "reader" ? reader.roi : zone.region, change: (region) => patch(target === "reader"
                            ? { reader: { roi: region } }
                            : {
                                visual: {
                                    zones: [{ ...zone, region }, ...visual.zones.slice(1)],
                                },
                            }) })] })] }));
}
var index = definePlugin(() => ({
    name: "VisionDeck",
    titleView: SP_JSX.jsx("strong", { children: "VisionDeck" }),
    content: SP_JSX.jsx(Panel, {}),
    icon: SP_JSX.jsx("span", { "aria-label": "VisionDeck", children: "\u25C9" }),
}));

export { index as default };
//# sourceMappingURL=index.js.map
