require "cgi"
require "erb"
require "json"
require "net/http"
require "socket"
require "tmpdir"
require "uri"

module StoreScreenshots
  ROOT = File.expand_path("../../..", __dir__)
  OUTPUT = File.join(ROOT, "apps/ios/screenshots")
  PORT = 8001

  # Runs the disposable demo server (apps/screenshots/server.py) around the block; yields the log with sign-in codes.
  def self.with_server
    begin
      TCPServer.open("127.0.0.1", PORT, &:close)
    rescue Errno::EADDRINUSE
      FastlaneCore::UI.user_error!("Port #{PORT} is busy. Stop its server before taking screenshots.")
    end

    Dir.mktmpdir("ahi-capture-server-", "/tmp") do |server_dir|
      log = File.join(server_dir, "server.log")
      server = Process.spawn(File.join(ROOT, ".venv/bin/python"), "-u", "-m", "apps.screenshots.server",
                             chdir: ROOT, out: log, err: [:child, :out])
      begin
        wait_for_server(server)
        yield log
      ensure
        stop_server(server)
      end
    end
  end

  def self.capture
    with_server do |log|
      Dir.mktmpdir(".ahi-captures-", File.dirname(OUTPUT)) do |workspace|
        stage = File.join(workspace, "screenshots")
        yield stage, log
        write_gallery(stage)
        replace_output(stage, workspace)
      end
    end
  end

  def self.wait_for_server(server)
    http = Net::HTTP.new("127.0.0.1", PORT, nil)
    http.open_timeout = http.read_timeout = 1
    120.times do
      if Process.waitpid(server, Process::WNOHANG)
        FastlaneCore::UI.user_error!("The local screenshot server exited before becoming ready.")
      end
      begin
        return if http.get("/salud").is_a?(Net::HTTPSuccess)
      rescue Errno::ECONNREFUSED, Errno::ECONNRESET, Net::OpenTimeout, Net::ReadTimeout
        # The server is still starting.
      end
      sleep 0.25
    end
    FastlaneCore::UI.user_error!("Timed out starting the local screenshot server.")
  end

  def self.stop_server(server)
    return if Process.waitpid(server, Process::WNOHANG)

    Process.kill("TERM", server)
    Process.wait(server)
  rescue Errno::ESRCH, Errno::ECHILD
    # The screenshot server already exited.
  end

  def self.verify_screenshots(stage)
    screens = JSON.parse(File.read(File.join(__dir__, "screens.json")))
    FastlaneCore::UI.user_error!("No screens are configured in screens.json") if screens.empty?
    expected = screens.flat_map do |screen|
      screen.fetch("anchors").keys.map { |locale| [locale, screen.fetch("name")] }
    end
    images = expected.map do |locale, name|
      files = Dir.glob(File.join(stage, locale, "*-#{name}.png"))
      unless files.size == 1 && File.size?(files.first)
        FastlaneCore::UI.user_error!("Expected one screenshot for #{locale}/#{name}")
      end
      [locale, name, File.basename(files.first)]
    end
    unless Dir.glob(File.join(stage, "*", "*.png")).size == expected.size
      FastlaneCore::UI.user_error!("The screenshot output does not match screens.json")
    end
    images
  end

  def self.write_gallery(stage)
    images_by_locale = verify_screenshots(stage).group_by(&:first)
    template = File.read(File.join(__dir__, "gallery.html.erb"))
    html = ERB.new(template, trim_mode: "-").result_with_hash(images_by_locale: images_by_locale)
    File.write(File.join(stage, "screenshots.html"), html, encoding: "UTF-8")
  end

  def self.replace_output(stage, workspace)
    backup = File.join(workspace, "previous")
    File.rename(OUTPUT, backup) if File.exist?(OUTPUT)
    begin
      File.rename(stage, OUTPUT)
    ensure
      File.rename(backup, OUTPUT) if File.exist?(backup) && !File.exist?(OUTPUT)
    end
  end
end
