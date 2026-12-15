import { start } from "./application.js";
import { installHints } from "./hints.ts";
import { showError } from "./shell.js";

installHints();
start().catch(showError);
