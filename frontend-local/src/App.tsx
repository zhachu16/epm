import { useEffect, useRef } from "react";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import { useServerEvents } from "./api/events";
import { useAppState } from "./api/hooks";
import { BottomPanel } from "./components/BottomPanel";
import { Center } from "./components/Center";
import { Explorer } from "./components/Explorer";
import { Inspector } from "./components/Inspector";
import { TopBar } from "./components/TopBar";
import { rememberRecent } from "./lib/recent";
import { setFormulaContext } from "./lib/monaco";
import { firstView } from "./lib/tree";
import { useStore } from "./store";

export default function App() {
  useServerEvents();
  const { data: state, error, isLoading } = useAppState();
  useEffect(() => {
    if (state) setFormulaContext(state);
  }, [state]);
  // Another model opened while this page missed the event (it was reconnecting): what was
  // open belongs to the last one
  const shownPath = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (!state) return;
    if (shownPath.current !== undefined && shownPath.current !== state.path) useStore.getState().reset();
    shownPath.current = state.path;
  }, [state]);
  // the model opens on its first table or analysis; the graph is the tab beside it
  useEffect(() => {
    if (state) useStore.getState().start(firstView(state.model));
  }, [state]);
  useEffect(() => {
    if (state?.path) rememberRecent({ path: state.path, name: state.name });
    if (state?.name) document.title = `${state.name} · epm`;
  }, [state?.path, state?.name]);

  if (isLoading) return <div className="empty">Loading model…</div>;
  if (error || !state) {
    return (
      <div className="empty">
        <p>Could not reach the epm session.</p>
        <p className="muted">{error instanceof Error ? error.message : "Is `fm serve` still running?"}</p>
      </div>
    );
  }

  return (
    <div className="app">
      <TopBar state={state} />
      <PanelGroup direction="horizontal" autoSaveId="epm-main" style={{ flex: 1, minHeight: 0 }}>
        <Panel defaultSize={18} minSize={12} order={1}>
          <Explorer state={state} />
        </Panel>
        <PanelResizeHandle className="resize-handle" />
        <Panel defaultSize={58} minSize={30} order={2}>
          <PanelGroup direction="vertical" autoSaveId="epm-center">
            <Panel defaultSize={66} minSize={20} order={1}>
              <Center state={state} />
            </Panel>
            <PanelResizeHandle className="resize-handle" />
            <Panel defaultSize={34} minSize={8} order={2}>
              <BottomPanel state={state} />
            </Panel>
          </PanelGroup>
        </Panel>
        <PanelResizeHandle className="resize-handle" />
        <Panel defaultSize={24} minSize={14} order={3}>
          <Inspector state={state} />
        </Panel>
      </PanelGroup>
    </div>
  );
}
