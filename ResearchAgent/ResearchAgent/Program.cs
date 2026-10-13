using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.FileProviders;
using ResearchAgent.Data;
using ResearchAgent.Services;
using System.Diagnostics;

var builder = WebApplication.CreateBuilder(args);

//SQLite database

//Location: Users-AppData-Local
//var appDataPath = Path.Combine(
//    Environment.GetFolderPath(
//        Environment.SpecialFolder.LocalApplicationData
//    ),
//    "Scientific Research Agent"
//);

//Location: Documents-MEGA
//var appDataPath = Path.Combine(
//    Environment.GetFolderPath(
//        Environment.SpecialFolder.UserProfile
//    ),
//    "Documents",
//    "MEGA",
//    "Moje projekty",
//    "ResearchAgent"
//);

//Location: OneDrive
var appDataPath = Path.Combine(
    Environment.GetFolderPath(
        Environment.SpecialFolder.UserProfile
    ),
    "OneDrive - Ústav experimentální medicíny",
    "Praha2005",
    "Research Agent"
);

Directory.CreateDirectory(appDataPath);

var databasePath = Path.Combine(
    appDataPath,
    "ResearchAgent.db"
);

Console.WriteLine($"SQLite database path: {databasePath}");

builder.Services.AddDbContext<ResearchAgentDbContext>(
    options =>
        options.UseSqlite(
            $"Data Source={databasePath}"
        )
);


//This line must be commented out when developing the application
//builder.WebHost.UseUrls("http://localhost:5000");


// Add services to the container
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddHttpClient(
    "ResearchApi",
    client =>
    {
        client.Timeout = TimeSpan.FromMinutes(10);
    }
);

builder.Services.AddCors(options =>
{
    options.AddPolicy(
        "ReactApp",
        policy =>
        {
            policy
                .WithOrigins("http://localhost:5173")
                .AllowAnyHeader()
                .AllowAnyMethod();
        }
    );
});

builder.Services.AddHostedService<FastApiService>();

var app = builder.Build();


// --------------------------------------------------
// INITIALIZE SQLITE DATABASE
// --------------------------------------------------
using (var scope = app.Services.CreateScope())
{
    ResearchAgentDbContext db = scope.ServiceProvider.GetRequiredService<ResearchAgentDbContext>();

    db.Database.Migrate();
}

// --------------------------------------------------
// REACT DIST FOLDER
// --------------------------------------------------
var reactDistPath = Path.Combine(
    app.Environment.ContentRootPath,
    "ClientApp",
    "dist"
);

Console.WriteLine(
    $"React dist path: {reactDistPath}"
);

if (!Directory.Exists(reactDistPath))
{
    throw new DirectoryNotFoundException(
        $"React dist folder was not found: {reactDistPath}"
    );
}

// --------------------------------------------------
// SERVE REACT STATIC FILES
// --------------------------------------------------
app.UseStaticFiles(
    new StaticFileOptions
    {
        FileProvider =
            new PhysicalFileProvider(reactDistPath)
    }
);

// --------------------------------------------------
// DEVELOPMENT TOOLS
// --------------------------------------------------
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

//app.UseHttpsRedirection();
app.UseCors("ReactApp");
app.UseAuthorization();

// --------------------------------------------------
// API CONTROLLERS
// --------------------------------------------------
app.MapControllers();

// --------------------------------------------------
// REACT FALLBACK
// --------------------------------------------------
app.MapFallbackToFile(
    "index.html",
    new StaticFileOptions
    {
        FileProvider =
            new PhysicalFileProvider(reactDistPath)
    }
);

var browserUrl = "http://localhost:5000";

if (!app.Environment.IsDevelopment())
{
    _ = Task.Run(async () =>
    {
        await Task.Delay(1500);

        try
        {
            string? firefoxPath = null;

            var firefox64 = @"C:\Program Files\Mozilla Firefox\firefox.exe";
            var firefox32 = @"C:\Program Files (x86)\Mozilla Firefox\firefox.exe";

            if (File.Exists(firefox64))
            {
                firefoxPath = firefox64;
            }
            else if (File.Exists(firefox32))
            {
                firefoxPath = firefox32;
            }

            if (firefoxPath != null)
            {
                Process.Start(
                    new ProcessStartInfo
                    {
                        FileName = firefoxPath,
                        Arguments = $"-new-window {browserUrl}",
                        UseShellExecute = true
                    }
                );
            }
            else
            {
                // Firefox not found:
                // use the default browser

                Process.Start(
                    new ProcessStartInfo
                    {
                        FileName = browserUrl,
                        UseShellExecute = true
                    }
                );
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine(
                $"Could not open browser automatically: {ex.Message}"
            );
        }
    }
    );
}

app.Run();