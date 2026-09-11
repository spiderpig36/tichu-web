import "./styles.css";


import { AppController } from "./appController";

const root = document.getElementById("app");
if (root === null) {
  throw new Error("Root element was not found.");
}
new AppController(root);
