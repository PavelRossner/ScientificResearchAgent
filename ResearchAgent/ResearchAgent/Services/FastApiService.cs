using System.Diagnostics;
using Microsoft.Extensions.Hosting;

namespace ResearchAgent.Services;

public class FastApiService : IHostedService
{
    private readonly IHostEnvironment environment;
    private Process? fastApiProcess;

    public FastApiService(IHostEnvironment environment)
    {
        this.environment = environment;
    }

    public Task StartAsync(CancellationToken cancellationToken)
    {
        string pythonPath;
        string workingDirectory;

        // ---------------------------------------------
        // DEVELOPMENT
        // ---------------------------------------------

        if (environment.IsDevelopment())
        {
            pythonPath = @"C:\Users\pavel\Documents\MEGA\Moje projekty\ResearchAgent\ScientificReviewAgent\.venv\Scripts\python.exe";
            workingDirectory = @"C:\Users\pavel\Documents\MEGA\Moje projekty\ResearchAgent\ScientificReviewAgent";
        }

        // ---------------------------------------------
        // PUBLISHED APPLICATION
        // ---------------------------------------------

        else
        {
            var applicationPath = AppContext.BaseDirectory;

            pythonPath =
                Path.Combine(
                    applicationPath,
                    "Python",
                    "python.exe"
                );

            workingDirectory =
                Path.Combine(
                    applicationPath,
                    "Python"
                );
        }

        // ---------------------------------------------
        // VALIDATE PATHS
        // ---------------------------------------------

        Console.WriteLine($"Python executable: {pythonPath}");
        Console.WriteLine($"Python working directory: {workingDirectory}");

        if (!File.Exists(pythonPath))
        {
            throw new FileNotFoundException(
                $"Python executable was not found: {pythonPath}"
            );
        }

        if (!Directory.Exists(workingDirectory))
        {
            throw new DirectoryNotFoundException(
                $"Python directory was not found: {workingDirectory}"
            );
        }

        // ---------------------------------------------
        // START FASTAPI
        // ---------------------------------------------

        var startInfo = new ProcessStartInfo
        {
            FileName = pythonPath,
            Arguments = "-m uvicorn research_api:app --host 127.0.0.1 --port 8000",
            WorkingDirectory = workingDirectory,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            CreateNoWindow = false
        };

        fastApiProcess = new Process
        {
            StartInfo = startInfo
        };

        fastApiProcess.OutputDataReceived +=
            (sender, e) =>
            {
                if (!string.IsNullOrEmpty(e.Data))
                {
                    Console.WriteLine($"[FastAPI] {e.Data}");
                }
            };


        fastApiProcess.ErrorDataReceived +=
            (sender, e) =>
            {
                if (!string.IsNullOrEmpty(e.Data))
                {
                    Console.WriteLine($"[FastAPI ERROR] {e.Data}");
                }
            };

        Console.WriteLine("Starting FastAPI research service...");

        fastApiProcess.Start();
        fastApiProcess.BeginOutputReadLine();
        fastApiProcess.BeginErrorReadLine();

        return Task.CompletedTask;
    }


    public Task StopAsync(CancellationToken cancellationToken)
    {
        if (
            fastApiProcess != null && !fastApiProcess.HasExited
        )
        {
            try
            {
                fastApiProcess.Kill(entireProcessTree: true);
                fastApiProcess.WaitForExit();
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Could not stop Python process: {ex.Message}");
            }
        }

        return Task.CompletedTask;
    }
}