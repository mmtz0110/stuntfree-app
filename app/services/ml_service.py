class MLService:
    @staticmethod
    def predict_stunting(
        usia_bulan: int,
        berat_badan: float,
        tinggi_badan: float,
        jenis_kelamin: int,
    ) -> tuple[str, float]:
        """Return a status and estimated recovery duration in months.

        Placeholder heuristic only: not a WHO Z-score calculation and not
        medical advice. Uses height, weight, age, and gender as rough inputs.
        """
        gender_offset = 0.5 if jenis_kelamin == 1 else 0.0
        tb_min_normal = 50 + (usia_bulan * 0.7) + gender_offset
        berat_min_normal = 3.3 + (usia_bulan * 0.17) + (gender_offset * 0.4)

        if (
            tinggi_badan < tb_min_normal - 4
            or berat_badan < berat_min_normal - 2.5
        ):
            return "Sangat Pendek (Severely Stunted)", 6.0
        if (
            tinggi_badan < tb_min_normal
            or berat_badan < berat_min_normal
        ):
            return "Pendek (Stunted)", 3.5
        return "Normal", 0.0
