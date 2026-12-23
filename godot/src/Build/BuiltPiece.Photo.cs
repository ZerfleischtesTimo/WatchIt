using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Photo;

namespace SmokeSpotters.Build;

/// <summary>Bilderrahmen: zeigt das Foto aus <see cref="Placed.Flag"/> vor dem Bild im Modell (Lage im Modell: <c>photo_m</c> in furniture.json).</summary>
public partial class BuiltPiece
{
    private MeshInstance3D? _photo;

    /// <summary>Haengt gerade ein eigenes Foto im Rahmen?</summary>
    public bool PhotoVisible => _photo is not null && Data.Flag > 0 && PhotoService.Current?.TextureOf(Data.Flag) is not null;

    private string PhotoPrompt()
    {
        var album = PhotoService.Current?.Album;
        if (album is not { Count: > 0 }) return $"{Tr(_nameKey)}: {Tr("PHOTO_NONE")}";
        var next = PhotoRules.Next(Data.Flag, album);
        var what = next == 0 ? Tr("PHOTO_OFF") : string.Format(Tr("PHOTO_NEXT"), album.Count - System.Linq.Enumerable.ToList(album).IndexOf(next), album.Count);
        return $"{Tr(_nameKey)}: {what}";
    }

    /// <summary>Alter Abzug aus Margits Zeit, je Rahmen ein anderer; auf allen Peers derselbe.</summary>
    private Texture2D OldPhoto()
    {
        const string p = "photo.old";
        return Res.Load<Texture2D>(GameData.Tuning.S($"{p}.{Data.Uid % GameData.Tuning.Count(p)}"));
    }

    /// <summary>Bild nach dem Stand zeigen; ohne eigenes Foto (oder solange es noch nicht da ist) haengt ein alter Abzug.</summary>
    public void ShowPhoto()
    {
        if (Function != FurnitureUse.Photo) return;
        var texture = (Data.Flag > 0 ? PhotoService.Current?.TextureOf(Data.Flag) : null) ?? OldPhoto();
        if (_photo is null)
        {
            var m = GameData.Db.FurnitureById[Data.Id].PhotoM!; // Mitte x, y, z, Breite, Hoehe, Drehung in Grad
            _photo = new MeshInstance3D
            {
                Name = "Photo", Position = new Vector3(m[0], m[1], m[2]), Rotation = new Vector3(0f, 0f, Mathf.DegToRad(m[5])),
                Mesh = new QuadMesh { Size = new Vector2(m[3], m[4]) }, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
                MaterialOverride = new StandardMaterial3D { Roughness = GameData.Tuning.F("photo.paper_roughness"), TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic },
            };
            AddChild(_photo);
        }
        ((StandardMaterial3D)_photo.MaterialOverride).AlbedoTexture = texture;
    }
}
