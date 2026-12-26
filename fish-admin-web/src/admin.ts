import type { Asset, Fish } from "./model";
export type Change = {
  fish: Fish;
  role: string;
  before: Asset;
  operationId: string;
  action:
    | { kind: "restore" }
    | {
        kind: "publish";
        blob: Blob;
        sha: string;
        originalSha: string;
        visual: true;
        content: true;
      };
};
export interface Admin {
  environment: string;
  list(): Promise<Fish[]>;
  denial(): Promise<string>;
  commit(
    change: Change,
    progress: (stage: string) => void,
  ): Promise<{ updated: Fish; result: Asset }>;
}
