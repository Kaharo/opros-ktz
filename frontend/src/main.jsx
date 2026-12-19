import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/onest";
import Form from "./form/Form.jsx";
import Home from "./home/Home.jsx";
import "./styles/base.css";

// вход и аналитика грузятся отдельно: пассажиру в поезде их качать незачем
const path = location.pathname;
let Page = Form;
if (path === "/" || /^\/opros\/?$/i.test(path)) {
  Page = Home;
} else if (path === "/login") {
  Page = lazy(() => import("./login/Login.jsx"));
  document.documentElement.classList.add("login-page");
} else if (path === "/results") {
  Page = lazy(() => import("./results/Results.jsx"));
  document.body.classList.add("dash");
}

createRoot(document.getElementById("app")).render(
  <StrictMode>
    <Suspense fallback={null}>
      <Page />
    </Suspense>
  </StrictMode>,
);
