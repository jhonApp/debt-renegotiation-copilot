// Test helper: read project files from disk (vitest runs with css disabled, so ?raw CSS comes back empty).
// @ts-ignore node builtin without @types/node
import { existsSync, readFileSync, readdirSync } from "node:fs";

declare const process: { cwd(): string };

export const read = (rel: string): string => readFileSync(`${process.cwd()}/${rel}`, "utf8");
export const exists = (rel: string): boolean => existsSync(`${process.cwd()}/${rel}`);
export const list = (rel: string): string[] => readdirSync(`${process.cwd()}/${rel}`);
