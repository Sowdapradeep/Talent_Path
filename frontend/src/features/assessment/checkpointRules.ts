/** The rules of a section checkpoint: the same proctoring as the independent assessment, and its coding question. */
export const checkpointRules = (leaveLimit: number, coding: boolean) => [
  coding ? "A few multiple-choice questions on this section, and a coding question. The coding question is mandatory: the checkpoint is cleared only when your code passes every test, the hidden ones too, and your score reaches the pass mark."
    : "A few multiple-choice questions on this section. Your score must reach the pass mark.",
  ...(coding ? ["The coding question opens in the coding workspace: Run tries your code on the examples or on your own input; Submit also runs hidden tests and can be repeated."] : []),
  "The checkpoint runs in full screen. Copy, paste, cut, drag-and-drop and right-click are turned off.",
  "Switching tabs, opening another window or leaving full screen counts as leaving the checkpoint.",
  leaveLimit === 2 ? "You can leave at most once. Leaving a second time ends the checkpoint, and it does not count."
    : `Leaving ${leaveLimit} times ends the checkpoint, and it does not count.`,
  "Asking the chatbot is allowed, but it turns the attempt into practice: you get a re-teach and retake it on your own.",
];
