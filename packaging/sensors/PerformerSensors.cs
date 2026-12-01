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

    // --disks: dados SMART de todos os discos (como o CrystalDiskInfo), uma linha JSON. Exige administrador.
    static void DumpDisks()
    {
        CultureInfo inv = CultureInfo.InvariantCulture;
        StringBuilder sb = new StringBuilder("[");
        bool first = true;
        try { DiskInfoToolkit.StorageManager.ReloadStorages(); } catch { }
        foreach (DiskInfoToolkit.Storage s in DiskInfoToolkit.StorageManager.Storages)
        {
            if (!first) sb.Append(",");
            first = false;
            DiskInfoToolkit.SmartInfo m = null;
            try { m = s.Smart; } catch { }
            sb.AppendFormat(inv,
                "{{\"n\":{0},\"model\":\"{1}\",\"fw\":\"{2}\",\"nvme\":{3},\"ssd\":{4},\"bus\":\"{5}\",\"size\":{6},\"removable\":{7}",
                s.DriveNumber, Esc(s.Model), Esc(s.Firmware), s.IsNVMe ? "true" : "false", s.IsSSD ? "true" : "false",
                s.BusType, s.TotalSize, s.IsRemoveableMedia ? "true" : "false");
            // Velocidade da conexão SATA (150/300/600): um SSD numa porta SATA II fica limitado a ~280 MB/s
            string link = "";
            try { if (s.ATAInfo != null) link = s.ATAInfo.TransferMode.ToString().Replace("TransferMode", ""); } catch { }
            sb.AppendFormat(inv, ",\"link\":\"{0}\"", Esc(link));
            if (m != null)
            {
                sb.AppendFormat(inv, ",\"temp\":{0},\"temp_warn\":{1},\"temp_crit\":{2},\"life\":{3},\"reads_gb\":{4},\"writes_gb\":{5},\"poh\":{6},\"cycles\":{7},\"attrs\":[",
                    Num(m.Temperature), Num(m.TemperatureWarning), Num(m.TemperatureCritical), Num(m.Life),
                    Num(m.HostReads), Num(m.HostWrites), m.DetectedPowerOnHours, m.PowerOnCount);
                bool firstAttr = true;
                if (m.SmartAttributes != null)
                    foreach (DiskInfoToolkit.SmartAttribute a in m.SmartAttributes)
                    {
                        if (!firstAttr) sb.Append(",");
                        firstAttr = false;
                        sb.AppendFormat(inv, "{{\"id\":{0},\"name\":\"{1}\",\"cur\":{2},\"worst\":{3},\"thr\":{4},\"raw\":{5}}}",
                            a.Attribute.ID, Esc(a.Info == null ? "" : a.Info.Name), a.Attribute.CurrentValue,
                            a.Attribute.WorstValue, a.Attribute.Threshold, a.Attribute.RawValueULong);
                    }
                sb.Append("]");
            }
            sb.Append("}");
        }
        sb.Append("]");
        Console.WriteLine(sb.ToString());
    }

    static string Num(object v)
    {
        return v == null ? "null" : Convert.ToString(v, CultureInfo.InvariantCulture);
    }

    static void Main(string[] args)
    {
        if (Array.IndexOf(args, "--disks") >= 0)
        {
            DumpDisks();
            return;
        }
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
            // Placas de vídeo (NVIDIA, AMD ou Intel): também carga, clock e consumo
            bool gpu = hw.HardwareType == HardwareType.GpuNvidia || hw.HardwareType == HardwareType.GpuAmd
                       || hw.HardwareType == HardwareType.GpuIntel;
            bool extra = gpu && (s.SensorType == SensorType.Load || s.SensorType == SensorType.Clock
                                 || s.SensorType == SensorType.Power);
            if (s.SensorType != SensorType.Temperature && s.SensorType != SensorType.Fan && !extra) continue;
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
