// What an Office Script sees besides the ECMAScript library and the namespaces ExcelScript and OfficeScript
// (office-scripts-docs.d.ts): console.log, whose output the editor shows and the connector returns as logs.
// No DOM: fetch, setTimeout, atob, TextEncoder and the like are missing on purpose (OFFICE_SCRIPTS OS-2).
interface Console {
    log(...data: unknown[]): void;
}
declare const console: Console;
