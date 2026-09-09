import "./styles.css";

import { GardenMusic } from "./gardenMusic";

import { AppController } from "./appController";

const root = document.getElementById("app");
if (root === null) {
  throw new Error("Root element was not found.");
}
new AppController(root);

new GardenMusic(root);
