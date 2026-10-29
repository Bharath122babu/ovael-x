import type { LearnerScreen, LearningLaunch } from "../../types";
import { lazy, Suspense, useState } from "react";
import { WorkspaceBoundary, WorkspaceLoading } from "../content/WorkspaceBoundary";
import { PageTransition } from "../content/MotionPrimitives";

const HomeScreen = lazy(() => import("./screens/HomeScreen").then(m => ({ default: m.HomeScreen })));
const LearnScreen = lazy(() => import("./screens/LearnScreen").then(m => ({ default: m.LearnScreen })));
const ProgressScreen = lazy(() => import("./screens/ProgressScreen").then(m => ({ default: m.ProgressScreen })));
const MaterialsScreen = lazy(() => import("./screens/MaterialsScreen").then(m => ({ default: m.MaterialsScreen })));
const SettingsScreen = lazy(() => import("./screens/SettingsScreen").then(m => ({ default: m.SettingsScreen })));
const CoursesScreen = lazy(() => import("./screens/CoursesScreen").then(m => ({ default: m.CoursesScreen })));
const ConnectionsScreen = lazy(() => import("./screens/ConnectionsScreen").then(m => ({ default: m.ConnectionsScreen })));
const HistoryScreen = lazy(() => import("./screens/HistoryScreen").then(m => ({ default: m.HistoryScreen })));

export function LearnerWorkspace({
  screen,
  onNavigate,
  learningLaunch,
}: {
  screen: LearnerScreen;
  onNavigate: (screen: LearnerScreen, launch?: LearningLaunch) => void;
  learningLaunch: LearningLaunch | null;
}) {
  // Load only on the first visit, then retain uncertain creation requests/drafts.
  const [coursesVisited, setCoursesVisited] = useState(screen === "courses");
  if (screen === "courses" && !coursesVisited) setCoursesVisited(true);
  const renderScreen = () => {
    switch (screen) {
      case "home":
        return <HomeScreen onNavigate={onNavigate} />;
      case "materials":
        return (
          <MaterialsScreen onLearn={(launch) => onNavigate("learn", launch)} />
        );
      case "history":
        return (
          <ProgressScreen onLearn={(launch) => onNavigate("learn", launch)} />
        );
      case "session-history":
        return (
          <HistoryScreen onLearn={(launch) => onNavigate("learn", launch)} />
        );
      case "connections":
        return <ConnectionsScreen />;
      case "settings":
        return <SettingsScreen />;
      default:
        return <LearnScreen onNavigate={onNavigate} launch={learningLaunch} />;
    }
  };

  return <>
    {(coursesVisited || screen === "courses") && <div hidden={screen !== "courses"}>
      <WorkspaceBoundary><Suspense fallback={<WorkspaceLoading />}>
      <CoursesScreen onLearn={(launch) => onNavigate("learn", launch)} onOpenSession={() => onNavigate("learn")} />
      </Suspense></WorkspaceBoundary>
    </div>}
    {screen !== "courses" && <WorkspaceBoundary key={screen}><Suspense fallback={<WorkspaceLoading />}>
      <PageTransition key={screen}>{renderScreen()}</PageTransition>
    </Suspense></WorkspaceBoundary>}
  </>;
}
