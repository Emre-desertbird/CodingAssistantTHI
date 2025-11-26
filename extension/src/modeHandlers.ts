import * as vscode from 'vscode';
import { loadMessages, clearMessages } from './extension';

export async function handleModeSwitch(mode: string, ctx: vscode.ExtensionContext) {
  let messages = loadMessages(mode); 

  console.log(`${mode} mode activated, ${messages.length} messages loaded`);

  return { success: true, mode, messages };
}
