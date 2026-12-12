import { start } from "./application.js";
import { showError } from "./shell.js";

start().catch(showError);
