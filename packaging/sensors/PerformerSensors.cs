// Leitor de sensores do Performer (temperaturas e ventoinhas de todos os componentes).
// Usa a LibreHardwareMonitorLib (MPL-2.0). Processador e placa-mãe exigem o driver PawnIO e administrador.
// Saída: uma linha JSON por intervalo no stdout. Encerra sozinho quando o Performer fecha a entrada (stdin).
// Compilado com o csc do .NET Framework (C# 5) — veja packaging/build_sensors.ps1.
using System;
using System.Globalization;
using System.Text;
using System.Threading;
using LibreHardwareMonitor.Hardware;

class PerformerSensors
{
    static volatile bool running = true;

    static string Esc(string s)
    {
        // Só ASCII na saída (independe da página de código do console) e sem caracteres de controle,
        // que alguns nomes de peças trazem (ex.: memória RAM lida pelo SPD).
        StringBuilder sb = new StringBuilder();
        foreach (char c in (s ?? "").Trim('\0', ' ', 'ÿ'))
        {
            if (c == '\\' || c == '"') sb.Append('\\').Append(c);
            else if (c < 0x20 || c > 0x7E) sb.AppendFormat("\\u{0:x4}", (int)c);
            else sb.Append(c);
        }
        return sb.ToString();
    }

    static void Main(string[] args)
    {
        int interval = 1000;
        bool once = Array.IndexOf(args, "--once") >= 0;

        // Quando o Performer fecha (ou some), a entrada padrão termina: encerramos junto.
        if (!once)
        {
            Thread watcher = new Thread(delegate ()
            {
                try { while (Console.In.ReadLine() != null) { } } catch { }
                running = false;
            });
            watcher.IsBackground = true;
            watcher.Start();
        }

        Computer computer = new Computer();
        computer.IsCpuEnabled = true;
        computer.IsMotherboardEnabled = true;
        computer.IsGpuEnabled = true;
        computer.IsStorageEnabled = true;
        computer.IsMemoryEnabled = true;
        computer.IsControllerEnabled = true;
        computer.IsPsuEnabled = true;
        computer.Open();

        CultureInfo inv = CultureInfo.InvariantCulture;
        while (running)
        {
            StringBuilder sb = new StringBuilder("[");
            bool first = true;
            foreach (IHardware hw in computer.Hardware)
                Dump(hw, sb, ref first, inv);
            sb.Append("]");
            Console.WriteLine(sb.ToString());
            Console.Out.Flush();
            if (once) break;
            for (int waited = 0; running && waited < interval; waited += 100)
                Thread.Sleep(100);
        }
        computer.Close();
    }

    static void Dump(IHardware hw, StringBuilder sb, ref bool first, CultureInfo inv)
    {
        try { hw.Update(); } catch { return; }
        foreach (ISensor s in hw.Sensors)
        {
            if (s.SensorType != SensorType.Temperature && s.SensorType != SensorType.Fan) continue;
            if (!s.Value.HasValue || float.IsNaN(s.Value.Value) || float.IsInfinity(s.Value.Value)) continue;
            if (!first) sb.Append(",");
            first = false;
            sb.AppendFormat(inv,
                "{{\"hw\":\"{0}\",\"kind\":\"{1}\",\"sensor\":\"{2}\",\"type\":\"{3}\",\"value\":{4:0.0}}}",
                Esc(hw.Name), hw.HardwareType, Esc(s.Name), s.SensorType, s.Value.Value);
        }
        foreach (IHardware sub in hw.SubHardware)
            Dump(sub, sb, ref first, inv);
    }
}
