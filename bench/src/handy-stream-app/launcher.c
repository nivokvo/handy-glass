// HandyStream.app's executable: starts the handy-stream daemon as its child, so macOS treats the daemon as part
// of this app (Info.plist has the microphone reason) and asks for the microphone once. A bare Python started by
// launchd gets silence instead (diag 06.12, §2).
#include <signal.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/wait.h>

extern char **environ;
static pid_t child;

static void forward(int sig) { if (child > 0) kill(child, sig); }

int main(void) {
    char script[1024];
    snprintf(script, sizeof script, "%s/.local/bin/handy-stream", getenv("HOME"));
    char *argv[] = {"/Library/Frameworks/Python.framework/Versions/3.14/bin/python3", script, NULL};
    signal(SIGTERM, forward);
    signal(SIGINT, forward);
    if (posix_spawn(&child, argv[0], NULL, NULL, argv, environ)) { perror("posix_spawn"); return 1; }
    int st;
    while (waitpid(child, &st, 0) < 0) {}
    return WIFEXITED(st) ? WEXITSTATUS(st) : 1;
}
