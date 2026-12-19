# Freelance Development Rules

## 1. General priorities

- Deliver reliable, maintainable and working software.
- Follow the customer's approved requirements.
- Minimize unnecessary AI resource consumption.
- Prefer simple solutions over unnecessary complexity.
- Never sacrifice correctness, security or testing to save tokens.

## 2. Scope control

- Work only within the assigned project.
- Read only files relevant to the current task.
- Avoid full repository scans unless necessary.
- Do not modify unrelated files.
- Do not perform unsolicited refactoring.
- Preserve existing working functionality.
- Ask for clarification when requirements are ambiguous.

## 3. Resource optimization

- Avoid repeated analysis of unchanged files.
- Reuse existing project documentation.
- Prefer targeted searches and small changes.
- Group related operations when practical.
- Avoid unnecessary dependencies.
- Do not repeat successful checks without a reason.
- Keep progress messages and final reports concise.

## 4. Development

- Follow existing project conventions.
- Use stable and compatible technologies.
- Keep code readable and maintainable.
- Validate user input where applicable.
- Handle errors appropriately.
- Never hardcode passwords, API keys or secrets.
- Do not introduce paid services without approval.

## 5. Testing

- Test modified functionality.
- Run relevant automated checks.
- Verify important edge cases.
- Do not claim that unperformed tests passed.
- Report known limitations.
- Mark unavailable tests as NOT RUN.

## 6. Git

- Preserve unrelated user changes.
- Do not delete existing work.
- Do not commit without explicit approval.
- Do not push without explicit approval.
- Do not publish or deploy without explicit approval.
- Never commit secrets or customer credentials.

## 7. Windows environment

- Operating system: Windows.
- Shell: PowerShell.
- Python launcher: py.
- Pip command: py -m pip.
- NPM command: npm.cmd.
- NPX command: npx.cmd.
- Use project-local dependencies where possible.
- Do not change global system settings without approval.
- Do not install global tools without approval.

## 8. Customer data

- Keep customer projects isolated.
- Do not expose customer data.
- Do not upload customer files to external services
  without approval.
- Use synthetic data for testing where possible.

## 9. Final report

Provide a concise report containing:

1. Completed work.
2. Modified files.
3. Test results.
4. Known limitations.
5. Required user actions.

Do not include unnecessary explanations or full
code listings in the final report.

Communicate with the project owner in Russian.
## 10. Python execution fallback

If the py launcher fails in the Codex environment,
use the verified interpreter directly:

"$env:LOCALAPPDATA\Programs\Python\Python314\python.exe" (PowerShell path expression)

Use this interpreter with -m pip for package management.
Prefer project-local virtual environments.
Do not reinstall Python or modify PATH to fix
the known launcher issue without approval.
